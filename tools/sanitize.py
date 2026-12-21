#!/usr/bin/env python3
"""把原始好幣紀錄換成暱稱版，輸出成 data.txt。

用法：
    python3 tools/sanitize.py raw.txt            # 寫進 data.txt
    pbpaste | python3 tools/sanitize.py          # 直接吃剪貼簿

對照表放在 names.local.json（不會進 git）。沒對到的名字會直接報出來，
避免不小心把真名推上公開的 repo。
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAP_FILE = ROOT / "names.local.json"
OUT_FILE = ROOT / "data.txt"

# 一行紀錄的最後一欄是使用者，抓 "<±N> Point" 後面的東西
TAIL = re.compile(r"([+\-−–]\s?\d+)\s*Point\s*(.*)$")


def load_map():
    if not MAP_FILE.exists():
        sys.exit(f"找不到 {MAP_FILE.name}，請先建立 {{\"真名\": \"暱稱\"}} 的對照表。")
    return json.loads(MAP_FILE.read_text(encoding="utf-8"))


PHONE = re.compile(r"(?<![\d<])0\d{9}(?!\d)")   # 台灣手機 10 碼；預約編號是 8 位數且包在 <> 裡，不能誤遮


def sanitize(text, mapping):
    out, unknown = [], set()
    for line in text.splitlines():
        stripped = line.rstrip()
        m = TAIL.search(stripped)
        if m and m.group(2).strip():
            name = m.group(2).strip()
            if name in mapping:
                stripped = stripped[: m.start(2)] + mapping[name]
            else:
                unknown.add(name)
        # 原因欄偶爾會直接寫真名＋電話（例如場館手動分割點數），在使用者欄處理完之後整行再遮一次
        for real, nick in mapping.items():
            stripped = stripped.replace(real, nick)
        stripped = PHONE.sub("***", stripped)
        # 場館手動扣點/分割的原因欄是自由文字，會夾別人的真名，整段換成固定文字，只留合約 id
        stripped = re.sub(r"(場館扣除);[^\t]*?(<\w+>)", r"\1;手動分割點數 \2", stripped)
        out.append(stripped)
    return "\n".join(out).rstrip() + "\n", unknown


def blocks(text):
    """把 data.txt 依「@@contract id」切成 {id: 該合約的所有行}。"""
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"@@contract\s+(\w+)", line)
        if m:
            cur = m.group(1)
            out[cur] = [line]
        elif cur:
            out[cur].append(line)
    return out


def carry_over(result):
    """合約到期後 17FIT 的「有效合約」頁就不顯示了，新抓的資料裡會少掉它。
    原本 data.txt 有、這次沒抓到的合約整塊沿用，不然到期的方案會憑空消失。"""
    if not OUT_FILE.exists():
        return result
    new_ids = set(blocks(result))
    kept = [v for k, v in blocks(OUT_FILE.read_text(encoding="utf-8")).items() if k not in new_ids]
    for lines in kept:
        result += "\n".join(lines).rstrip() + "\n"
    return result


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else None
    text = pathlib.Path(src).read_text(encoding="utf-8") if src else sys.stdin.read()

    # 空輸入通常代表上游（例如自動抓資料的腳本）失敗了，不是真的要清空 data.txt。
    # 2026-08-17 實際發生過一次：scrape 那支因為缺套件而炸掉、印出空字串，
    # 這裡不擋的話就會直接把 39 筆紀錄的 data.txt 蓋成 0 筆。
    if not text.strip():
        sys.exit("輸入是空的，不寫入 data.txt——這通常代表資料來源那邊出錯了，不是真的沒資料。")

    mapping = load_map()
    result, unknown = sanitize(text, mapping)

    if unknown:
        sys.exit(
            "以下名字不在對照表裡，先補進 names.local.json 再跑一次："
            + "、".join(sorted(unknown))
        )

    result = carry_over(result)
    rows = sum(1 for line in result.splitlines() if "Point" in line)
    if rows == 0:
        sys.exit("解析出來 0 筆點數紀錄，這個帳號不可能真的沒紀錄——不寫入，資料來源那邊八成格式跑掉了。")

    OUT_FILE.write_text(result, encoding="utf-8")
    print(f"寫入 {OUT_FILE}（{rows} 筆點數紀錄）")


if __name__ == "__main__":
    main()
