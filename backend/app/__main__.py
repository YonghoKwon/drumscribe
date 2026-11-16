from backend.app import runtime
import argparse
import uvicorn

parser = argparse.ArgumentParser(description='drumscribe local audio transcription server')
parser.add_argument('--host',default='127.0.0.1')
parser.add_argument('--port',type=int,default=8000)
parser.add_argument('--ssl-certfile')
parser.add_argument('--ssl-keyfile')
args = parser.parse_args()
uvicorn.run('backend.app.main:app',host=args.host,port=args.port,workers=1,
            ssl_certfile=args.ssl_certfile,ssl_keyfile=args.ssl_keyfile)
