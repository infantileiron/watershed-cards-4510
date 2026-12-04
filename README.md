# 汀苇流域馆·自然步道观测卡检索

流域科普馆把样线站点的物候观测卡按天气、开放日与访问距离检索，再交给讲解员核对步行串点。

## 本地运行

运行环境为 Python 3.11.2。只使用标准库，SQLite 以 WAL 模式保存状态。

```sh
python3 -m app seed
python3 -m app demo
python3 -m app deltas --limit 4
python3 -m app --actor demo-viewer --role viewer search examples/query.json
python3 -m app --actor demo-viewer --role viewer search examples/dirty-query.json
python3 -m app operate examples/operation.json --key sample-operation
python3 -m unittest
```

正常样例首条结果为 `reed-east`。异常样例命令报告结构化输入错误。

## 业务流程

- 08:00 导入新一轮冬季观测卡
- 08:15 依访客偏好查询河岸泥痕与留鸟
- 08:20 降雨后重新核对临水站卡和最大步行范围
- 08:25 编辑单卡发现倒排指纹落后，结果暂时剔除该卡
- 08:27 局部重建改动卡倒排，确认其余索引保持一致

## HTTP 服务

设置三个不同的 CATALOG_*_TOKEN 后运行 `python3 -m app serve --seed`。使用 Docker 时，也可运行 `docker compose up --build`。默认绑定同机的 8000 端口。

可用接口见 [HTTP 字段](docs/http.md)，上线与回滚规则见 [变更发布](docs/releases.md)。
