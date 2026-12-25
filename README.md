# citeguard


[![ci](https://github.com/xuange-hu/citeguard/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/xuange-hu/citeguard/actions/workflows/ci.yml) [![v1](https://img.shields.io/badge/tag-v1-blue)](https://github.com/xuange-hu/citeguard/releases/tag/v1)

RAG citation grounding verifier。零依赖 Python 3.10+，text/json 双出口共用同一份 Report，任何结论都带证据行。

## 为什么存在

Grounding score = |claim tokens ∩ source tokens| / |claim tokens| after stopword removal. / Numeric claims get a separate exact check; a wrong number is never 'close enough'.

## 三步跑通

```bash
cd citeguard
python -m pip install "citeguard @ git+https://github.com/xuange-hu/citeguard@v1"
python -m citeguard --answer config/example-answer.txt --sources config/example-sources.json
python -m citeguard --answer config/example-answer.txt --sources config/example-sources.json --format json
python -m citeguard --answer config/example-answer.txt --sources config/example-sources.json --threshold 0.5
```

第一条命令输出：

```text
citeguard report
  sentences   : 3
  citations   : 3
  findings    : 1
  [high    ] CG004 answer:3 numeric mismatch
             evidence: S1 missing numbers 32 in `The tag is 32 bytes .`
  note: lexical overlap is a cheap triage signal; semantic entailment requires a model review
```

## 输出

- text：人读报告，含每条 finding 的证据行与 note。
- json：机器消费，字段与 text 来自同一对象；`--fail-on` 控制 findings 退出码；解析或 I/O 错误固定退出 2。
- 零命中时强制输出 note："未命中不等于安全"。

## 设计要点

- Grounding score = |claim tokens ∩ source tokens| / |claim tokens| after stopword removal.
- Numeric claims get a separate exact check; a wrong number is never 'close enough'.
- Every finding points to the sentence index and source id, so a reviewer can jump to it.

## 许可

MIT
