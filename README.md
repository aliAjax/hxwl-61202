# hxwl-61202

Python Flask后端：社区共享工具柜借用 + 窑炉烧制记录。

## Port

61202

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
flask --app app run --host 0.0.0.0 --port 61202
```

## 存储

使用 SQLite 单文件存储：`tool_cabinet.db`

## API

### 工具柜

- `GET /health`
- `POST /tools`
- `GET /tools`
- `POST /tools/{tool_id}/borrow`
- `POST /tools/{tool_id}/return`
- `POST /tools/{tool_id}/damage`
- `GET /borrows`
- `GET /borrows/open`

### 材料字典

维护常用泥料和釉料名称，不强制绑定烧制批次。

- `POST /materials` — 新增材料
  - Body: `{ "type": "clay" | "glaze", "name": "材料名称" }`
- `GET /materials` — 材料列表
  - Query: `?type=clay` 或 `?type=glaze` 按类型过滤，不传则返回全部
- `DELETE /materials/{material_id}` — 删除材料

### 窑炉烧制批次

创建批次时泥料/釉料字段为自由文本，不强制引用材料字典。

- `POST /kiln-batches` — 创建烧制批次
  - Body:
    ```json
    {
      "batch_no": "批次号（可选）",
      "clay": "泥料（自由文本，可选）",
      "glaze": "釉料（自由文本，可选）",
      "temperature": 1230.0,
      "firing_date": "2026-06-13",
      "status": "firing",
      "note": "备注（可选）"
    }
    ```
- `GET /kiln-batches` — 烧制批次列表
- `GET /kiln-batches/{batch_id}` — 获取单个批次详情
