
import uvicorn

from app2 import app
from common.config import get_config

if __name__ == '__main__':
    uvicorn.run(
        app,
        host='0.0.0.0',
        port=get_config()['api']['port'],
    )
