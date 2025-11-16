# gRPC Banking Demo

This repository contains a small demo of a distributed banking system using gRPC and Protocol Buffers.

Files:
- `banking.proto` - protobuf service and message definitions.
- `server.py` - gRPC server implementing AccountService and TransactionService.
- `client.py` - simple client script demonstrating calls and tests.
- `requirements.txt` - Python dependencies.

Quick start (Windows PowerShell):

1. Create and activate a virtual environment (optional but recommended). Use a Python 3 interpreter.

```powershell
# On Windows use the Python launcher to pick Python 3 if 'python' maps to Python 2
py -3 -m venv .venv; .\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Start the server (this will generate `banking_pb2.py` and `banking_pb2_grpc.py` if missing):

```powershell
# If your system has both Python 2 and 3, use the Python launcher to run with Python 3:
py -3 server.py
# or: python3 server.py (if python3 is on PATH)
```

4. In another terminal, run the client demo:

```powershell
py -3 client.py
# or: python3 client.py
```

Notes:
- The server uses an in-memory store (no persistence). Sample users `alice`, `bob`, `carol` are pre-populated.
- Transfer amounts are validated (positive and sufficient funds). Errors are returned as gRPC status codes.
- If you prefer to pre-generate the Python protobuf modules manually, run:

```powershell
python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. banking.proto
```

Running tests
----------------

Install test dependency (pytest is included in requirements.txt):

```powershell
pip install -r requirements.txt
py -3 -m pytest -q
```

If you run into import or generation problems, ensure `grpcio-tools` is installed and the commands are run from the repository root.
