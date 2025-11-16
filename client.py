# client.py
# Simple script demonstrating calls to AccountService and TransactionService
import os
import grpc
import sys


def ensure_proto_generated():
	# Try import; if missing, attempt to generate with grpc_tools
	try:
		import banking_pb2  # type: ignore
		import banking_pb2_grpc  # type: ignore
		return
	except Exception:
		pass

	try:
		from grpc_tools import protoc
	except Exception:
		raise RuntimeError("grpc_tools not installed; please install from requirements.txt")

	proto_path = os.path.abspath(".")
	proto_file = os.path.join(proto_path, "banking.proto")
	try:
		import pkg_resources
		proto_include = pkg_resources.resource_filename('grpc_tools', '_proto')
	except Exception:
		proto_include = None

	args = ["", "-I" + proto_path]
	if proto_include:
		args.append("-I" + proto_include)
	args.extend([
		"--python_out=" + proto_path,
		"--grpc_python_out=" + proto_path,
		proto_file,
	])
	if protoc.main(args) != 0:
		raise RuntimeError("protoc failed to generate python files")


ensure_proto_generated()

import banking_pb2
import banking_pb2_grpc


SERVER = 'localhost:50051'

# Require Python 3 for the client demo as well
if sys.version_info[0] < 3:
	sys.stderr.write("This client requires Python 3. Run with the Python 3 interpreter (e.g. py -3 client.py).\n")
	sys.exit(1)


def get_balance(stub, user_id):
	try:
		resp = stub.GetBalance(banking_pb2.GetBalanceRequest(user_id=user_id))
		print("Balance for {}: {}".format(user_id, resp.balance))
	except grpc.RpcError as e:
		print("GetBalance failed: {}: {}".format(e.code(), e.details()))


def transfer(stub, from_id, to_id, amount, remark=""):
	try:
		resp = stub.InitiateTransfer(banking_pb2.InitiateTransferRequest(
			from_user_id=from_id, to_user_id=to_id, amount=amount, remark=remark
		))
		print("Transfer status: {}, tx_id={}".format(resp.status, resp.transaction_id))
	except grpc.RpcError as e:
		print("Transfer failed: {}: {}".format(e.code(), e.details()))


def history(stub, user_id):
	try:
		resp = stub.GetTransactionHistory(banking_pb2.GetHistoryRequest(user_id=user_id))
		print("Transaction history for {} ({} records):".format(user_id, len(resp.transactions)))
		for t in resp.transactions:
			ts = t.timestamp.ToDatetime().isoformat() + 'Z'
			print(" {}: {} -> {} | {} | {} | {}".format(t.transaction_id, t.from_user_id, t.to_user_id, t.amount, ts, t.remark))
	except grpc.RpcError as e:
		print("GetHistory failed: {}: {}".format(e.code(), e.details()))


def run_demo():
	with grpc.insecure_channel(SERVER) as channel:
		acc_stub = banking_pb2_grpc.AccountServiceStub(channel)
		tx_stub = banking_pb2_grpc.TransactionServiceStub(channel)

		# Initial balances
		get_balance(acc_stub, 'alice')
		get_balance(acc_stub, 'bob')

		# Successful transfer
		transfer(tx_stub, 'alice', 'bob', 200.0, remark='rent')

		# Balances after transfer
		get_balance(acc_stub, 'alice')
		get_balance(acc_stub, 'bob')

		# Transfer with insufficient funds
		transfer(tx_stub, 'carol', 'alice', 50.0, remark='loan')

		# History
		history(tx_stub, 'alice')
		history(tx_stub, 'bob')


if __name__ == '__main__':
	run_demo()