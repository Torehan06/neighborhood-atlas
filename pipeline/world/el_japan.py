"""Tokyo (23 Special Wards) and Osaka (24 Wards) official ward-level election archives.

Sources:
- Tokyo Metropolitan Election Commission (https://www.senkyo.metro.tokyo.lg.jp/):
  House of Representatives proportional representation (2000-2026) and Governor (2016-2024 CSVs).
- Osaka City Election Commission (https://www.city.osaka.lg.jp/senkyo/):
  House of Representatives PR (2014-2026), House of Councillors PR (2013-2025),
  Osaka Mayor (2011-2026), Osaka Governor (2011, 2015), and Metropolis Referendums (2015, 2020).

Writes site/tokyo/district_elections.json and site/osaka/district_elections.json.
"""
import csv
import io
import json
import re
from collections import defaultdict

from bs4 import BeautifulSoup
from wcommon import ROOT, get

RAW = ROOT / "data" / "raw" / "world" / "jp_votes"

TOKYO_WARDS = {
    "千代田区": "Chiyoda", "中央区": "Chūō", "港区": "Minato", "新宿区": "Shinjuku",
    "文京区": "Bunkyō", "台東区": "Taitō", "墨田区": "Sumida", "江東区": "Kōtō",
    "品川区": "Shinagawa", "目黒区": "Meguro", "大田区": "Ōta", "世田谷区": "Setagaya",
    "渋谷区": "Shibuya", "中野区": "Nakano", "杉並区": "Suginami", "豊島区": "Toshima",
    "北区": "Kita", "荒川区": "Arakawa", "板橋区": "Itabashi", "練馬区": "Nerima",
    "足立区": "Adachi", "葛飾区": "Katsushika", "江戸川区": "Edogawa",
}

OSAKA_WARDS = {
    "都島区": "Miyakojima", "福島区": "Fukushima", "此花区": "Konohana", "西区": "Nishi",
    "港区": "Minato", "大正区": "Taishō", "天王寺区": "Tennōji", "浪速区": "Naniwa",
    "西淀川区": "Nishiyodogawa", "東淀川区": "Higashiyodogawa", "東成区": "Higashinari", "生野区": "Ikuno",
    "旭区": "Asahi", "城東区": "Jōtō", "阿倍野区": "Abeno", "住吉区": "Sumiyoshi",
    "東住吉区": "Higashisumiyoshi", "西成区": "Nishinari", "淀川区": "Yodogawa", "鶴見区": "Tsurumi",
    "住之江区": "Suminoe", "平野区": "Hirano", "北区": "Kita", "中央区": "Chūō",
}

PARTIES = {
    "自由民主党": "LDP (自民党)",
    "立憲民主党": "CDP (立憲民主党)",
    "日本維新の会": "Ishin (日本維新の会)",
    "公明党": "Komeito (公明党)",
    "日本共産党": "JCP (日本共産党)",
    "国民民主党": "DPP (国民民主党)",
    "れいわ新選組": "Reiwa (れいわ新選組)",
    "参政党": "Sanseito (参政党)",
    "社会民主党": "SDP (社会民主党)",
    "日本保守党": "Conservative (日本保守党)",
    "チームみらい": "Team Mirai (チームみらい)",
    "中道改革連合": "Chūdō (中道改革連合)",
    "無所属連合": "Ind. Coalition (無所属連合)",
    "民主党": "DPJ (民主党)",
    "民進党": "DP (民進党)",
    "希望の党": "Kibō (希望の党)",
    "みんなの党": "Your Party (みんなの党)",
    "維新の党": "JIP (維新の党)",
    "日本未来の党": "Tomorrow (日本未来の党)",
    "新党改革": "Shintō Kaikaku (新党改革)",
    "幸福実現党": "HRP (幸福実現党)",
    "ＮＨＫから国民を守る党": "NHK Party",
    "NHKから国民を守る党": "NHK Party",
    "自由党": "Liberal (自由党)",
    "保守党": "Conservative (保守党)",
    "保守新党": "New Conservative (保守新党)",
    "新党日本": "New Party Nippon (新党日本)",
    "国民新党": "PNP (国民新党)",
    "社会党": "SDP/Socialist (社会党)",
    "無所属の会": "Independents (無所属の会)",
    "政党自由連合": "Liberal League (政党自由連合)",
    "生活の党": "People's Life (生活の党)",
    "次世代の党": "Future Gen (次世代の党)",
    "賛成": "Yes (賛成)",
    "反対": "No (反対)",
}


def match_ward(mapping, raw):
    s = re.sub(r"[\s\u3000]+", "", raw or "")
    if s in mapping:
        return mapping[s], False
    if s.endswith("区計") and s[:-1] in mapping:
        return mapping[s[:-1]], False
    m = re.match(r"^(.+?)[0-9０-９]+区$", s)
    if m and (m.group(1) + "区") in mapping:
        return mapping[m.group(1) + "区"], True
    return None, False


def label_choice(raw):
    s = re.sub(r"[\s\u3000]+", " ", (raw or "").replace("\u3000", " ")).strip()
    compact = s.replace(" ", "")
    return PARTIES.get(compact, PARTIES.get(s, s))


def num(s):
    if s is None:
        return None
    m = re.search(r"[\d,]+(?:\.\d+)?", str(s))
    return float(m.group(0).replace(",", "")) if m else None


def clean_shares(votes, max_items=9):
    tot = sum(votes.values())
    if tot <= 0:
        return None
    items = sorted(votes.items(), key=lambda t: (-t[1], t[0]))
    if len(items) > max_items:
        head = items[:max_items]
        tail = sum(v for _, v in items[max_items:])
        if tail > 0:
            head.append(("Other", tail))
        items = head
    out = {}
    for k, v in items:
        sh = round(100 * v / tot, 1)
        if sh > 0:
            out[k] = sh
    return out


def decode_jp(b):
    for enc in ("utf-8-sig", "utf-8", "cp932", "shift_jis", "euc-jp"):
        try:
            txt = b.decode(enc)
            if any(k in txt for k in ("区", "選挙", "投票", "開票")):
                return txt
        except UnicodeDecodeError:
            pass
    return b.decode("utf-8", errors="replace")


def fetch_soup(url, cache_name):
    p = get(url, RAW / cache_name, headers={"User-Agent": "neighborhood-atlas data pipeline"})
    return BeautifulSoup(decode_jp(p.read_bytes()), "html.parser")


def table_grid(tb):
    """Expand an HTML <table> with colspan/rowspan into a dense 2D list of stripped cell strings."""
    rows = []
    spans = {}
    for r_i, tr in enumerate(tb.find_all("tr")):
        row = []
        c_i = 0
        cells = iter(tr.find_all(["th", "td"]))
        while True:
            while (r_i, c_i) in spans:
                row.append(spans.pop((r_i, c_i)))
                c_i += 1
            cell = next(cells, None)
            if cell is None:
                break
            cs = int(cell.get("colspan") or 1)
            rs = int(cell.get("rowspan") or 1)
            val = re.sub(r"[\s\u3000]+", " ", cell.get_text(" ", strip=True)).strip()
            for dc in range(cs):
                for dr in range(rs):
                    if dr == 0:
                        row.append(val)
                    else:
                        spans[(r_i + dr, c_i + dc)] = val
            c_i += cs
        rows.append(row)
    return rows


def tokyo_shu_turnout(url, cache_name):
    if not url:
        return {}
    soup = fetch_soup(url, cache_name)
    exact, parts = {}, defaultdict(lambda: [0.0, 0.0])
    for tb in soup.find_all("table"):
        for row in table_grid(tb):
            if not row:
                continue
            w, is_sub = match_ward(TOKYO_WARDS, row[0])
            if not w or len(row) < 5:
                continue
            reg = num(row[1])
            cast = num(row[2])
            pct = num(row[4])
            if is_sub and reg and cast:
                parts[w][0] += reg
                parts[w][1] += cast
            elif not is_sub and reg is not None and pct is not None and 0 <= pct <= 100:
                exact[w] = (round(pct, 1), int(round(reg)))
    for w, (reg, cast) in parts.items():
        if w not in exact and reg > 0 and cast <= reg:
            exact[w] = (round(100 * cast / reg, 1), int(round(reg)))
    return exact


def build_tokyo():
    (RAW / "tokyo").mkdir(parents=True, exist_ok=True)
    B = "https://www.senkyo.metro.tokyo.lg.jp"
    SHU = [
        ("tk_shu00", "2000 House of Representatives (PR block)", 2000, "shuugiin-sokuhou2000", "hirei-result", "shuugiin-turnout2000-hirei"),
        ("tk_shu03", "2003 House of Representatives (PR block)", 2003, "shuugiin-sokuhou2003-11", "hirei-result-details", "shuugiin-turnout2003-hirei"),
        ("tk_shu05", "2005 House of Representatives (PR block)", 2005, "shuugiin-sokuhou2005", "hirei-result-details", "shuugiin-turnout2005-hirei"),
        ("tk_shu09", "2009 House of Representatives (PR block)", 2009, "shuugiin-sokuhou2009", "hirei-result-details", None),
        ("tk_shu12", "2012 House of Representatives (PR block)", 2012, "shuugiin-sokuhou2012", "hirei-result-details", None),
        ("tk_shu14", "2014 House of Representatives (PR block)", 2014, "shuugiin-sokuhou2014", "hirei-result-details", None),
        ("tk_shu17", "2017 House of Representatives (PR block)", 2017, "shuugiin-sokuhou2017", "hirei-result-details", "shuugiin-turnout2017-hirei"),
        ("tk_shu21", "2021 House of Representatives (PR block)", 2021, "shuugiin-sokuhou2021", "hirei-result-details", "shuugiin-turnout2021-hirei"),
        ("tk_shu24", "2024 House of Representatives (PR block)", 2024, "shuugiin-sokuhou202410", "hirei-result-details", "shuugiin-turnout2024-hirei"),
        ("tk_shu26", "2026 House of Representatives (PR block)", 2026, "shuugiin-sokuhou202602", "hirei-result-details", "shuugiin-turnout2026-hirei"),
    ]
    TOCH_CSV = [
        ("tk_gov16", "2016 Tokyo Governor", 2016, "tochiji-sokuhou2016", "/documents/d/senkyo/h28tochiji_touhyo_3", "/documents/d/senkyo/h28tochiji_kaihyo_kouhoshatokuhyo_3"),
        ("tk_gov20", "2020 Tokyo Governor", 2020, "tochiji-sokuhou2020", "/documents/d/senkyo/r2_tochiji_touhyo", "/documents/d/senkyo/r2_tochiji_kaihyo_kouhoshatokuhyo"),
        ("tk_gov24", "2024 Tokyo Governor", 2024, "tochiji-sokuhou2024", "/documents/d/senkyo/r6_tochiji_touhyo", "/documents/d/senkyo/r6_tochiji_kaihyo_kouhoshatokuhyo"),
    ]

    wards = {w: {} for w in TOKYO_WARDS.values()}
    events = []

    for eid, label, year, slug, res_path, turn_path in SHU:
        url = f"{B}/election/shuugiin-all/{slug}/{res_path}"
        soup = fetch_soup(url, f"tokyo/{eid}.html")
        turn = tokyo_shu_turnout(f"{B}/election/shuugiin-all/{slug}/{turn_path}", f"tokyo/{eid}_turn.html") if turn_path else {}
        grid = table_grid(soup.find("table"))
        hdr = grid[0]
        skip_cols = {0} | {i for i, h in enumerate(hdr) if h in ("合計", "計")}
        exact_votes, sub_votes = {}, defaultdict(lambda: defaultdict(float))
        for row in grid[1:]:
            if not row:
                continue
            w, is_sub = match_ward(TOKYO_WARDS, row[0])
            if not w:
                continue
            votes = {}
            for i in range(1, min(len(hdr), len(row))):
                if i in skip_cols or not hdr[i]:
                    continue
                v = num(row[i])
                if v and v > 0:
                    votes[label_choice(hdr[i])] = v
            if is_sub:
                for p, v in votes.items():
                    sub_votes[w][p] += v
            elif votes:
                exact_votes[w] = votes
        for w, votes in sub_votes.items():
            if w not in exact_votes:
                exact_votes[w] = dict(votes)
        matched = 0
        for w, votes in exact_votes.items():
            sh = clean_shares(votes, max_items=12)
            if sh:
                t_pct, reg = turn.get(w, (None, None))
                wards[w][eid] = [t_pct, reg, sh]
                matched += 1
        assert matched == 23, (eid, matched)
        events.append({"id": eid, "label": label, "year": year, "url": url})

    for eid, label, year, slug, t_doc, k_doc in TOCH_CSV:
        t_path = get(B + t_doc, RAW / f"tokyo/{eid}_t.csv", headers={"User-Agent": "neighborhood-atlas data pipeline"})
        k_path = get(B + k_doc, RAW / f"tokyo/{eid}_k.csv", headers={"User-Agent": "neighborhood-atlas data pipeline"})
        turn = {}
        for r in csv.reader(io.StringIO(decode_jp(t_path.read_bytes()))):
            if not r:
                continue
            hit = [(idx, match_ward(TOKYO_WARDS, c)) for idx, c in enumerate(r[:2])]
            idx, w = next(((i, w_) for i, (w_, is_sub) in hit if w_ and not is_sub), (None, None))
            if not w:
                continue
            nums = [num(c) for c in r[idx + 1 :] if num(c) is not None]
            if len(nums) >= 12 and nums[2] > 0:
                pct = nums[11] if nums[11] <= 100 else 100 * nums[5] / nums[2]
                turn[w] = (round(pct, 1), int(round(nums[2])))

        krows = list(csv.reader(io.StringIO(decode_jp(k_path.read_bytes()))))
        top_idx = next(i for i, r in enumerate(krows) if r and "千代田区" in r[0].replace("\u3000", ""))
        cand_rows = [i for i, r in enumerate(krows[:top_idx]) if sum(1 for c in r if re.fullmatch(r"[\d０-９]+", c.strip())) >= 5]
        names = []
        if cand_rows:
            cand_start = cand_rows[-1]
            meta = krows[cand_start + 1 : cand_start + 3]
            for col in range(len(krows[cand_start])):
                parts = [re.sub(r"[\s\u3000]+", "", meta[r_i][col]) for r_i in range(len(meta)) if col < len(meta[r_i])]
                names.append(" ".join(p for p in parts if p))
        else:
            hdr_row = next(r for r in krows[:top_idx] if any("／" in c for c in r))
            for col, cell in enumerate(hdr_row):
                if "／" in cell:
                    parts = [re.sub(r"[\s\u3000]+", " ", p).strip() for p in cell.split("／")]
                    names.append(parts[1] if len(parts) > 1 else parts[0])
                else:
                    names.append("")
        matched = 0
        for r in krows[top_idx:]:
            if not r:
                continue
            w, is_sub = match_ward(TOKYO_WARDS, r[0])
            if is_sub or not w:
                continue
            votes = {}
            for col in range(1, min(len(names), len(r))):
                if not names[col]:
                    continue
                v = num(r[col])
                if v and v > 0:
                    votes[names[col]] = votes.get(names[col], 0.0) + v
            sh = clean_shares(votes, max_items=7)
            if sh:
                t_pct, reg = turn.get(w, (None, None))
                wards[w][eid] = [t_pct, reg, sh]
                matched += 1
        assert matched == 23, (eid, matched)
        events.append({"id": eid, "label": label, "year": year, "url": f"{B}/election/tochiji-all/{slug}"})

    events.sort(key=lambda e: (e["year"], e["id"]))
    out = {
        "scope": "Ward-level election results across Tokyo's 23 Special Wards (2000–2026)",
        "note": "Official Tokyo Metropolitan Election Commission returns by Special Ward (区). Mapped neighbourhoods (町) sit inside these 23 wards; ward figures are not disaggregations to individual towns.",
        "source_name": "Tokyo Metropolitan Election Commission (東京都選挙管理委員会)",
        "source_url": f"{B}/election/",
        "elections": events,
        "districts": wards,
    }
    (ROOT / "site/tokyo/district_elections.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"  tokyo: {len(events)} contests across 23 wards")


def build_osaka():
    (RAW / "osaka").mkdir(parents=True, exist_ok=True)
    B = "https://www.city.osaka.lg.jp/contents/wdu240/sokuhoukekka/"
    CONTESTS = [
        # Mayor
        ("os_may11", "2011 Osaka Mayor", 2011, "kaihyo_data_10.html", "tohyo_data_10.html"),
        ("os_may14", "2014 Osaka Mayor", 2014, "kaihyo_data_10_h26.html", "tohyo_data_10_h26.html"),
        ("os_may15", "2015 Osaka Mayor", 2015, "kaihyo_data_10_1.html", "tohyo_data_10_1.html"),
        ("os_may19", "2019 Osaka Mayor", 2019, "kaihyo_data_10_H31.html", "tohyo_data_11_H31.html"),
        ("os_may23", "2023 Osaka Mayor", 2023, "kaihyo_data_10_R50409.html", "tohyo_data_10_R50409.html"),
        ("os_may26", "2026 Osaka Mayor", 2026, "kaihyo_data_10_R80208.html", "tohyo_data_10_R80208.html"),
        # Governor
        ("os_gov11", "2011 Osaka Governor", 2011, "kaihyo_data_07.html", "tohyo_data_07.html"),
        ("os_gov15", "2015 Osaka Governor", 2015, "kaihyo_data_07_1.html", "tohyo_data_07_1.html"),
        # Referendums
        ("os_ref15", "2015 Osaka Metropolis Plan referendum", 2015, "kaihyo_data_10_h27.html", "tohyo_data_10_h27.html"),
        ("os_ref20", "2020 Osaka Metropolis Plan referendum", 2020, "kaihyo_data_10_r21101.html", "tohyo_data_10_r21101.html"),
        # House of Councillors (PR)
        ("os_san13", "2013 House of Councillors (PR)", 2013, "kaihyo_data_05h25.html", "tohyo_data_05h25.html"),
        ("os_san16", "2016 House of Councillors (PR)", 2016, "kaihyo_data_05h28.html", "tohyo_data_05h28.html"),
        ("os_san19", "2019 House of Councillors (PR)", 2019, "kaihyo_data_05r1.html", "tohyo_data_05r1.html"),
        ("os_san22", "2022 House of Councillors (PR)", 2022, "kaihyo_data_05-R4san.html", "tohyo_data_05-R4san.html"),
        ("os_san25", "2025 House of Councillors (PR)", 2025, "kaihyo_data_05_R70720.html", "tohyo_data_05_R70720.html"),
        # House of Representatives (PR)
        ("os_shu14", "2014 House of Representatives (PR)", 2014, "kaihyo_data_02_h26.html", "tohyo_data_02_h26.html"),
        ("os_shu17", "2017 House of Representatives (PR)", 2017, "kaihyo_data_02_h29.html", "tohyo_data_02_h29.html"),
        ("os_shu21", "2021 House of Representatives (PR)", 2021, "kaihyo_data_02_r3.html", "tohyo_data_02_r3.html"),
        ("os_shu24", "2024 House of Representatives (PR)", 2024, "kaihyo_data_02_R61027.html", "tohyo_data_02_R61027.html"),
        ("os_shu26", "2026 House of Representatives (PR)", 2026, "kaihyo_data_02_R80208.html", "tohyo_data_02_R80208.html"),
    ]

    wards = {w: {} for w in OSAKA_WARDS.values()}
    events = []

    for eid, label, year, kfile, tfile in CONTESTS:
        # Turnout table
        turn = {}
        tsoup = fetch_soup(B + tfile, f"osaka/{eid}_t.html")
        tgrid = table_grid(tsoup.find("table"))
        for row in tgrid:
            if not row:
                continue
            w, is_sub = match_ward(OSAKA_WARDS, row[0])
            if is_sub or not w:
                continue
            # [区名, 男, 女, 計 (reg), 男, 女, 計 (cast), 男, 女, 計 (pct), ...] OR simpler
            if len(row) >= 10:
                reg = num(row[3])
                pct = num(row[9])
            elif len(row) >= 4:
                reg = num(row[1])
                pct = num(row[3])
            else:
                continue
            if reg is not None and pct is not None and 0 <= pct <= 100:
                turn[w] = (round(pct, 1), int(round(reg)))

        # Vote table
        ksoup = fetch_soup(B + kfile, f"osaka/{eid}_k.html")
        kgrid = table_grid(ksoup.find("table"))
        data_start = next(i for i, r in enumerate(kgrid) if r and match_ward(OSAKA_WARDS, r[0])[0])
        hdr = kgrid[0]
        sub = kgrid[1] if data_start > 1 else []
        cols = []
        seen_c = set()
        for idx, h in enumerate(hdr):
            if idx < 3 or not h:
                continue
            # multi-row PR table has 3 columns per party (total, party votes, candidate votes); pick only total
            if sub and idx < len(sub) and "得票総数" in sub[idx] and h in seen_c:
                continue
            seen_c.add(h)
            cols.append((idx, label_choice(h)))

        matched = 0
        for row in kgrid[data_start:]:
            if not row:
                continue
            w, is_sub = match_ward(OSAKA_WARDS, row[0])
            if is_sub or not w:
                continue
            votes = {}
            for idx, nm in cols:
                if idx < len(row):
                    v = num(row[idx])
                    if v and v > 0:
                        votes[nm] = v
            sh = clean_shares(votes, max_items=10)
            if sh:
                t_pct, reg = turn.get(w, (None, None))
                wards[w][eid] = [t_pct, reg, sh]
                matched += 1
        assert matched == 24, (eid, matched)
        events.append({"id": eid, "label": label, "year": year, "url": B + kfile})

    events.sort(key=lambda e: (e["year"], e["id"]))
    out = {
        "scope": "Ward-level election results across Osaka's 24 wards (2011–2026)",
        "note": "Official Osaka City Election Commission returns by ward (区), including House of Representatives, House of Councillors, Mayor, Governor, and the 2015 and 2020 Metropolis Plan referendums. Mapped neighbourhoods (町) sit inside these 24 wards.",
        "source_name": "Osaka City Election Commission (大阪市選挙管理委員会)",
        "source_url": "https://www.city.osaka.lg.jp/senkyo/category/3545-0-0-0-0-0-0-0-0-0.html",
        "elections": events,
        "districts": wards,
    }
    (ROOT / "site/osaka/district_elections.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(f"  osaka: {len(events)} contests across 24 wards")


if __name__ == "__main__":
    build_tokyo()
    build_osaka()
