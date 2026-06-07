# Contributing

感谢你考虑为 `sqlite-snapshot-diff` 做贡献。

## 开发原则

- 保持标准库优先
- 快照结构要向后兼容
- 输出必须稳定，便于自动化与测试
- 新功能优先补测试

## 本地开发

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## 提交建议

- 为行为变化补充测试
- 更新 README 与 CHANGELOG
- 保持 CLI 帮助文本清晰

## 不应提交的内容

- 虚拟环境
- 缓存目录
- 构建产物
- 数据库中的真实敏感数据
- 密钥、令牌、凭据

## English

Contributions are welcome. Please keep the project standard-library-first, preserve snapshot format stability, add tests for behavior changes, and avoid committing secrets or sensitive real-world data.
