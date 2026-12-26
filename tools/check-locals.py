#!/usr/bin/env python3
"""提交前静态检查：函数体里用到的循环变量必须已声明。

起因：MsdcDxe.c 的 ACMD41 循环用了 `Attempt` 却没在该函数里声明，
CI 里编译 18 秒后才报 `use of undeclared identifier 'Attempt'`。
这个脚本把它提前到本地，用法：

    python3 tools/check-locals.py edk2/overlay/Silicon/MediaTek/MT6735Pkg/Drivers/MsdcDxe/MsdcDxe.c

规则很窄，只查「for (X = …)」里的裸标识符：在该函数作用域内必须先出现声明
（`UINT32 X;`、`UINTN X;`、`UINT16 X;`、`INT32 X;`、`BOOLEAN X;` 等）。
"""
import re
import sys

DECL = re.compile(
    r'^\s*(?:STATIC\s+)?(?:CONST\s+)?'
    r'(UINT8|UINT16|UINT32|UINT64|UINTN|INT8|INT16|INT32|INT64|INTN|BOOLEAN|CHAR8|CHAR16|EFI_STATUS)\s+'
    r'(\w+)\s*(?:\[[^\]]*\])?\s*(?:=\s*[^;]+)?;'
)
FOR = re.compile(r'\bfor\s*\(\s*([A-Za-z_]\w*)\s*=')
FUNC_START = re.compile(r'^([A-Z][A-Za-z0-9_]*)\s*\($')


def functions(lines):
    """粗分函数：形如  `EFI_STATUS` 换行 `Name (` 换行 `  args)` 换行 `{`。"""
    i = 0
    while i < len(lines):
        m = FUNC_START.match(lines[i].rstrip())
        if m:
            j = i
            while j < len(lines) and lines[j].strip() != '{':
                j += 1
            if j < len(lines):
                depth = 0
                k = j
                while k < len(lines):
                    depth += lines[k].count('{') - lines[k].count('}')
                    if depth == 0 and k > j:
                        break
                    k += 1
                yield m.group(1), j, k
                i = k
        i += 1


def check(path):
    lines = open(path, encoding='utf-8').read().split('\n')
    problems = []
    for name, start, end in functions(lines):
        declared = set()
        for idx in range(start, end + 1):
            line = lines[idx]
            dm = DECL.match(line)
            if dm:
                declared.add(dm.group(2))
            fm = FOR.search(line)
            if fm:
                var = fm.group(1)
                # 循环变量可能是结构体成员（如 a->b），FOR 正则已排除
                if var not in declared:
                    problems.append((idx + 1, name, var, line.strip()))
    return problems


def main():
    if len(sys.argv) < 2:
        print('usage: check-locals.py <file.c> [...]', file=sys.stderr)
        return 2
    bad = 0
    for path in sys.argv[1:]:
        for ln, func, var, text in check(path):
            bad += 1
            print(f'{path}:{ln}: 函数 {func}() 里的循环变量 `{var}` 未声明 -> {text}', file=sys.stderr)
    if bad:
        print(f'!! {bad} 处未声明的循环变量', file=sys.stderr)
        return 1
    print('check-locals: OK（所有 for 循环变量都有声明）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
