# Handoff Checks · 交付前检查

发文件、导入表格之前，用三个小命令排查常见遗漏。所有检查共用一个只读脚本，使用 Python 3.10+ 的标准库。

    git clone https://github.com/MOOM-hhh/handoff-checks.git
    cd handoff-checks
    python handoff.py --help

## ZIP 清单核对

    python handoff.py zip-list delivery.zip delivery.txt

清单使用 UTF-8，每行写一个应交付的路径。

    brief.pdf
    assets/cover.png

命令会列出 ZIP 里缺少、多出和重复的文件路径。路径相对于 ZIP 根目录，区分大小写。清单中的空行和 ZIP 中的目录条目会跳过。检查只读取 ZIP 的目录信息。

## 文件编号检查

    python handoff.py file-gaps scans "page-{}.pdf" 1 40

检查指定文件夹中的文件，要求编号 1 到 40 都出现。用 `{}` 代替文件名里的编号，前缀和后缀按原样匹配。连续缺号会合并为区间，`page-003.pdf` 和 `page-3.pdf` 算作同号，范围以外的编号也会列出。

## Excel 编号转换检查

    python handoff.py excel-ids examples/ids.csv order_id tracking

输入带表头的 UTF-8 CSV，再列出要检查的列名。工具会定位以零开头的多位数字串、超过 15 位的数字串，以及 `4E05` 这类可能触发科学计数法的编号。报告给出行号和列号。Excel 可在导入时将这些列设为文本。[Microsoft 关于自动转换的说明](https://support.microsoft.com/en-au/excel/keeping-leading-zeros-and-large-numbers)

## 退出码和测试

退出码 0 表示通过，1 表示发现问题，2 表示参数或输入有误。

    python -m unittest -v

## 可复用的 Skills

[按用途浏览 Skills 目录](skills/README.md)，其中包括纸雕 PPT 的制作方法和可编辑示例。

[MIT 许可证](LICENSE)
