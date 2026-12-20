# building2sim 免费接入体检（本地预览入口）

这是一个只依赖 Python 标准库的本地落地页与提交服务：

- 首页：[index.html](index.html)；
- 服务端：[server.py](server.py)；
- 提交记录：运行时在 `examples/lead/data/submissions.jsonl`（git 忽略，不入库）；
- 启动：

```powershell
python examples\lead\server.py --host 127.0.0.1 --port 8799
```

打开 <http://127.0.0.1:8799/lead/>。

## 当前能力

- 浏览器提交表单后，服务端用当前公开能力矩阵做规则初判，生成 `B2S-…` 体检编号；
- 不接收文件上传，不调用外部服务，不自动发邮件/微信；
- 结果只作为接入初筛建议，不是工程验收、报价或交付承诺；
- 页面明确展示当前上限：T3/T8/T10/T11/T12 是切片、没有 Isaac/PhysX 运行时验收、
  没有真实客户通过率或付费试点。

查看提交（本机）：

```powershell
Get-Content examples\lead\data\submissions.jsonl -Encoding utf8
```

## 正式公开上线前还需要

- 部署到公网 HTTPS 域名/对象存储或无服务器函数；
- 替换本地 JSONL 为受控数据库与通知渠道（邮件/企业微信）；
- 增补隐私政策、数据留存/删除、同意记录、反垃圾/限流与管理员鉴权。
