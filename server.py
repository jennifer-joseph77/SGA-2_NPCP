"""
server.py

Simple gRPC server implementing AccountService and TransactionService.
If the generated protobuf python modules are missing, this server will try
to generate them using grpc_tools.protoc (so make sure grpcio-tools is installed).

Run: python server.py
"""
 
import os
import sys
import time
import uuid
from concurrent import futures
from datetime import datetime

import grpc

# Require Python 3 for this demo. If your system's `python` points to Python 2,
# run the server with an explicit Python 3 interpreter (e.g. `python3 server.py`).
if sys.version_info[0] < 3:
	sys.stderr.write("This server requires Python 3. Please run with a Python 3 interpreter (e.g. python3).\n")
	sys.exit(1)


def generate_proto():
	# Generate banking_pb2.py and banking_pb2_grpc.py if they don't exist
	if os.path.exists("banking_pb2.py") and os.path.exists("banking_pb2_grpc.py"):
		return
	try:
		from grpc_tools import protoc
	except Exception:
		print("grpc_tools not available. Please install requirements from requirements.txt")
		raise

	proto_path = os.path.abspath(".")
	proto_file = os.path.join(proto_path, "banking.proto")
	# grpc_tools ships built-in proto includes (for well-known types like Timestamp)
	try:
		import pkg_resources
		proto_include = pkg_resources.resource_filename('grpc_tools', '_proto')
	except Exception:
		proto_include = None

	args = [
		"",
		"-I" + proto_path,
	]
	if proto_include:
		args.append("-I" + proto_include)
	args.extend([
		"--python_out=" + proto_path,
		"--grpc_python_out=" + proto_path,
		proto_file,
	])
	print("Generating protobuf code from banking.proto...")
	if protoc.main(args) != 0:
		raise RuntimeError("protoc failed")


generate_proto()

import banking_pb2
import banking_pb2_grpc
from google.protobuf.timestamp_pb2 import Timestamp
from bank_store import BankStore, InsufficientFunds, NotFound
import argparse


store = None  # will be initialized in main


class AccountServiceServicer(banking_pb2_grpc.AccountServiceServicer):
	def GetBalance(self, request, context):
		user_id = request.user_id
		try:
			bal = store.get_balance(user_id)
		except NotFound:
			context.abort(grpc.StatusCode.NOT_FOUND, "User '{}' not found".format(user_id))
		return banking_pb2.GetBalanceResponse(user_id=user_id, balance=bal)

	def UpdateBalance(self, request, context):
		user_id = request.user_id
		delta = request.amount
		try:
			new_bal = store.update_balance(user_id, delta)
		except NotFound:
			context.abort(grpc.StatusCode.NOT_FOUND, "User '{}' not found".format(user_id))
		except InsufficientFunds:
			context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Insufficient funds")
		return banking_pb2.UpdateBalanceResponse(user_id=user_id, new_balance=new_bal)


class TransactionServiceServicer(banking_pb2_grpc.TransactionServiceServicer):
	def InitiateTransfer(self, request, context):
		from_id = request.from_user_id
		to_id = request.to_user_id
		amount = request.amount
		remark = request.remark

		# Validation
		if amount <= 0:
			context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Transfer amount must be positive")
		try:
			tx = store.initiate_transfer(from_id, to_id, amount, remark=remark)
		except NotFound as e:
			context.abort(grpc.StatusCode.NOT_FOUND, "User '{}' not found".format(e.args[0]))
		except InsufficientFunds:
			context.abort(grpc.StatusCode.FAILED_PRECONDITION, "Insufficient funds")
		except ValueError as e:
			context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(e))

		tx_id = tx["transaction_id"]
		ts_val = tx["timestamp"]
		ts = Timestamp()
		# ts may be iso string (sqlite) or datetime
		if isinstance(ts_val, str):
			# parse isoformat
			try:
				dt = datetime.fromisoformat(ts_val)
			except Exception:
				dt = datetime.utcnow()
		else:
			dt = ts_val
		ts.FromDatetime(dt)
		return banking_pb2.InitiateTransferResponse(transaction_id=tx_id, status="SUCCESS")

	def GetTransactionHistory(self, request, context):
		user_id = request.user_id
		try:
			hist = store.get_history(user_id)
		except NotFound:
			context.abort(grpc.StatusCode.NOT_FOUND, "User '{}' not found".format(user_id))
		resp = banking_pb2.GetHistoryResponse()
		for r in hist:
			tr = banking_pb2.TransactionRecord(
				transaction_id=r["transaction_id"],
				from_user_id=r["from_user_id"],
				to_user_id=r["to_user_id"],
				amount=r["amount"],
				remark=r.get("remark", ""),
			)
			ts_val = r.get("timestamp")
			ts = Timestamp()
			if isinstance(ts_val, str):
				try:
					dt = datetime.fromisoformat(ts_val)
					ts.FromDatetime(dt)
				except Exception:
					pass
			else:
				try:
					ts.FromDatetime(ts_val)
				except Exception:
					pass
			tr.timestamp.CopyFrom(ts)
			resp.transactions.append(tr)
		return resp


def serve(port=50051):
	server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
	banking_pb2_grpc.add_AccountServiceServicer_to_server(AccountServiceServicer(), server)
	banking_pb2_grpc.add_TransactionServiceServicer_to_server(TransactionServiceServicer(), server)
	server.add_insecure_port("[::]:{}".format(port))
	server.start()
	print("Server started on port {}".format(port))
	try:
		while True:
			time.sleep(86400)
	except KeyboardInterrupt:
		server.stop(0)


def main():
	global store
	parser = argparse.ArgumentParser()
	parser.add_argument("--port", type=int, default=50051)
	parser.add_argument("--db", default=None, help="Path to sqlite DB file (optional)")
	args = parser.parse_args()
	if args.db:
		store = BankStore(args.db)
	else:
		store = BankStore(None)
	serve(port=args.port)


if __name__ == '__main__':
	main()