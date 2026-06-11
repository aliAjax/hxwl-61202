# hxwl-61202

Python Flask后端：社区共享工具柜借用。

## Port

61202

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --host 0.0.0.0 --port 61202
```

## API

- `GET /health`
- `POST /tools`
- `GET /tools`
- `POST /tools/{tool_id}/borrow`
- `POST /tools/{tool_id}/return`
- `POST /tools/{tool_id}/damage`
- `GET /borrows`
- `GET /borrows/open`
