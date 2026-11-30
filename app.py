"""Ứng dụng phân tích Vietlott độc lập."""
import streamlit as st
import pandas as pd
from analytics import frequency_table, gap_table, pair_table, draw_metrics, score_candidates
from data_loader import load_vietlott
from generator import make_sets
from data_sources import fetch_vietlott
from ticket_checker import expand_ticket, check_tickets, rolling_backtest, normalize_power535_ticket
from lotto535_analyzer import generate_tickets as generate_power535_tickets

st.set_page_config(page_title="Vietlott Analysis Lab", page_icon="🎯", layout="wide")
st.title("🎯 VIETLOTT ANALYSIS LAB")
st.caption("Phân tích Power 6/55, Mega 6/45 và Lotto 5/35. Với Power 6/55, 6 số chính và số đặc biệt được thống kê riêng; số đặc biệt không tham gia tần suất 6 số chính.")

# Bingo18 is isolated from the legacy ticket analysis and never reads fixtures.
selected = st.sidebar.selectbox("Loại vé", ["MEGA645", "POWER535", "POWER655", "BINGO18"])
if selected == "BINGO18":
    import json
    import sqlite3
    from pathlib import Path
    st.subheader("Bingo18")
    st.info("Nguồn Vietlott chưa được xác minh. Chưa bật thu thập trực tiếp.")
    live, history = st.tabs(["Trực tiếp", "Lịch sử"])
    archive = Path(__file__).resolve().parent / "bingo18" / "archive.sqlite3"
    rows = []
    if archive.is_file():
        try:
            with sqlite3.connect(archive.as_uri() + "?mode=ro", uri=True) as db:
                rows = db.execute("SELECT draw_id,published,payload,source FROM draws WHERE mode=? ORDER BY published DESC,draw_id DESC", ("public",)).fetchall()
        except sqlite3.Error:
            st.warning("Không đọc được kho kết quả công khai.")
    with live:
        st.caption("Kết quả công khai gần nhất đã lưu; không phải luồng trực tiếp.")
        if rows:
            draw_id, published, payload, source = rows[0]
            st.write(f"Kỳ {draw_id} · {published}")
            st.json(json.loads(payload))
            st.caption(source)
        else:
            st.info("Chưa có kết quả công khai đã xác minh.")
    with history:
        if not rows:
            st.caption("Chưa có lịch sử công khai.")
        for draw_id, published, payload, source in rows[:100]:
            with st.expander(f"Kỳ {draw_id} · {published}"):
                st.json(json.loads(payload))
                st.caption(source)
    st.stop()

with st.sidebar:
    st.header("Nguồn dữ liệu")
    upload = st.file_uploader("Tải CSV lịch sử Vietlott", type=["csv"])
    st.caption("CSV mẫu: data/vietlott_template.csv")

try:
    if upload is not None:
        raw = load_vietlott(upload)
    else:
        with st.spinner("Đang tải dữ liệu Vietlott..."):
            raw = pd.concat([fetch_vietlott("POWER655"), fetch_vietlott("MEGA645"), fetch_vietlott("POWER535")], ignore_index=True)
    games = sorted(raw["game"].unique().tolist())
    if not games:
        st.warning("Chưa có dữ liệu Vietlott.")
        st.stop()
    if selected not in games:
        st.warning("Chưa có dữ liệu cho loại vé đã chọn.")
        st.stop()
    data = raw[raw["game"] == selected].copy()
    is_535 = selected == "POWER535"
    cols = ["n1", "n2", "n3", "n4", "n5"] if is_535 else ["n1", "n2", "n3", "n4", "n5", "n6"]
    universe = 35 if is_535 else (55 if selected == "POWER655" else 45)
    if len(data) < 10:
        st.warning("Cần tối thiểu 10 kỳ quay để thống kê ổn định.")
        st.stop()
    recent_n = st.slider("Số kỳ gần nhất đưa vào thống kê", 10, len(data), min(200, len(data)))
    subset = data.tail(recent_n)
    draws = subset[cols].astype(int).values.tolist()
    flat = [n for draw in draws for n in draw]
    freq = frequency_table(flat, universe)
    gaps = gap_table(draws, universe)
    st.subheader(f"Phân tích {selected}")
    st.caption(f"Phạm vi dữ liệu: {data['date'].min():%d/%m/%Y} – {data['date'].max():%d/%m/%Y}")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Số kỳ đã nạp", f"{len(data):,}")
    c2.metric("Kỳ đang phân tích", f"{len(subset):,}")
    c3.metric("Số lớn nhất", universe)
    c4.metric("Kỳ mới nhất", str(data.iloc[-1]["draw_id"]))
    t1, t2, t3, t4, t5, t6 = st.tabs(["Tần suất & gan", "Cặp số", "Cấu trúc kỳ quay", "Bộ số tham khảo", "Dữ liệu", "Dò vé & kiểm định"])
    with t1:
        a, b = st.columns(2)
        with a:
            st.markdown("**Tần suất cao nhất**")
            st.dataframe(freq.head(20), use_container_width=True, hide_index=True)
        with b:
            st.markdown("**Số lâu chưa xuất hiện**")
            st.dataframe(gaps.head(20), use_container_width=True, hide_index=True)
        st.bar_chart(freq.set_index("Số")["Số lần"])
        if "special" in subset.columns and selected in {"POWER655", "POWER535"}:
            special = pd.to_numeric(subset["special"], errors="coerce").dropna().astype(int)
            if not special.empty:
                st.markdown("**Số đặc biệt Power 6/55 — quay riêng sau 6 số chính, chỉ dùng xét Jackpot 2**")
                special_freq = special.value_counts().rename_axis("Số đặc biệt").reset_index(name="Số lần")
                st.dataframe(special_freq, use_container_width=True, hide_index=True)
            missing_special = int(pd.to_numeric(subset["special"], errors="coerce").isna().sum())
            if missing_special:
                st.caption(f"Có {missing_special} kỳ trong phạm vi đang xem chưa có dữ liệu số đặc biệt; hệ thống không tự điền hoặc suy đoán.")
    with t2:
        st.dataframe(pair_table(draws, 30), use_container_width=True, hide_index=True)
    with t3:
        metrics = draw_metrics(draws)
        st.dataframe(metrics.tail(100).iloc[::-1], use_container_width=True, hide_index=True)
        st.bar_chart(metrics.set_index("Kỳ")[["Tổng", "Delta"]])
    with t4:
        st.caption("Điểm là công thức xếp hạng thống kê nội bộ, không phải xác suất trúng.")
        if is_535:
            from lotto535_analyzer import load_draws as load_power535_draws
            history_535 = load_power535_draws()
            k = st.slider("Số bộ Lotto 5/35 muốn tạo", 1, 10, 5, key="power535_generate_count")
            generated_535 = generate_power535_tickets(history_535[-recent_n:], count=k)
            preview = [{"5 số chính": " - ".join(f"{n:02d}" for n in x["main_numbers"]), "Số đặc biệt": f"{x['special']:02d}"} for x in generated_535]
            st.dataframe(pd.DataFrame(preview), use_container_width=True, hide_index=True)
            if preview:
                st.download_button("Tải bộ số Lotto 5/35 CSV", pd.DataFrame(preview).to_csv(index=False).encode("utf-8-sig"), "power535_bo_so.csv", "text/csv")
        else:
            ranked = score_candidates(freq, gaps, universe, universe)
            st.dataframe(ranked.head(20), use_container_width=True, hide_index=True)
            n = st.selectbox("Số lượng số mỗi bộ", [6, 7, 8], index=0)
            k = st.slider("Số bộ muốn tạo", 1, 10, 5)
            sets = make_sets(ranked, count=n, sets=k)
            st.dataframe(pd.DataFrame(sets), use_container_width=True, hide_index=True)
            if sets:
                st.download_button("Tải bộ số CSV", pd.DataFrame(sets).to_csv(index=False).encode("utf-8-sig"), "bo_so_tham_khao.csv", "text/csv")
    with t5:
        st.dataframe(data.sort_values("date", ascending=False), use_container_width=True, hide_index=True)
        st.download_button("Tải dữ liệu đã chuẩn hóa", data.to_csv(index=False).encode("utf-8-sig"), "vietlott_clean.csv", "text/csv")
    with t6:
        if selected in {"POWER655", "MEGA645", "POWER535"}:
            st.markdown("### Bộ dò vé dùng chung")
            st.caption("Chọn Power 6/55 hoặc Mega 6/45 ở danh sách Loại vé phía trên. Bộ dò tự áp dụng đúng giới hạn số và luật giải của trò chơi đang chọn.")
            ticket_text = st.text_area(f"Các bộ vé {selected}", placeholder=("08 23 30 34 38 47\n01 12 20 30 40 55" if selected == "POWER655" else "03 12 20 30 38 45\n01 09 18 27 36 44"), height=110, key=f"shared_ticket_input_{selected}")
            draw_options = data.sort_values("date").reset_index(drop=True)
            draw_labels = [
                f"#{row.draw_id} · {row.date:%d/%m/%Y}"
                for row in draw_options.itertuples()
            ]
            selected_label = st.selectbox("Chọn kỳ quay để dò", draw_labels, index=len(draw_labels)-1)
            draw_index = draw_labels.index(selected_label)
            selected_draw = draw_options.iloc[draw_index]
            main_result = [int(selected_draw[f"n{i}"]) for i in range(1, 6 if is_535 else 7)]
            special_value = pd.to_numeric(pd.Series([selected_draw.get("special")]), errors="coerce").iloc[0]
            special_result = None if pd.isna(special_value) else int(special_value)
            st.caption(
                f"Kết quả kỳ #{selected_draw['draw_id']}: "
                + " – ".join(f"{n:02d}" for n in main_result)
                + (f" | Đặc biệt: {special_result:02d}" if special_result is not None else (" | Chưa có số đặc biệt" if selected == "POWER655" else " | Mega 6/45 không có số đặc biệt"))
            )
            if st.button("Dò các vé đã nhập", key=f"run_{selected.lower()}_ticket_check"):
                parsed = []
                errors = []
                for line_no, line in enumerate(ticket_text.splitlines(), 1):
                    if not line.strip():
                        continue
                    try:
                        if is_535:
                            norm_main, norm_special = normalize_power535_ticket(line)
                            parsed.append([*norm_main, norm_special])
                        else:
                            parsed.extend(expand_ticket(line.replace(",", " ").replace("-", " ").replace(";", " ").split(), universe=universe))
                    except ValueError as err:
                        errors.append(f"Dòng {line_no}: {err}")
                if errors:
                    for err in errors:
                        st.error(err)
                if parsed:
                    checked = check_tickets(parsed, main_result, special_result, game=selected)
                    st.dataframe(pd.DataFrame(checked), use_container_width=True, hide_index=True)
                    winners = sum(row["Mã giải"] != "NONE" for row in checked)
                    st.metric("Số vé có giải", f"{winners}/{len(checked)}")
            st.divider()
            st.markdown(f"### Kiểm định thuật toán {selected} theo kiểu cuốn chiếu")
            st.caption("Mỗi kỳ chỉ dùng dữ liệu các kỳ trước để tạo bộ số; sau đó mới đối chiếu với kỳ kế tiếp. Cách này tránh lấy dữ liệu tương lai để dự đoán quá khứ.")
            history_limit = st.slider("Số kỳ đầu làm dữ liệu khởi động", 100, min(500, len(data)-1), min(200, len(data)-1), key="ticket_backtest_window")
            tickets_per_draw = st.slider("Số bộ tạo cho mỗi kỳ kiểm định", 1, 10, 5, key="ticket_backtest_count")
            if st.button("Chạy kiểm định thuật toán hiện tại", key=f"run_{selected.lower()}_backtest"):
                chronological = data.sort_values("date").reset_index(drop=True)
                draw_records = []
                for row in chronological.itertuples():
                    special_raw = getattr(row, "special", None)
                    special_num = None if pd.isna(special_raw) else int(special_raw)
                    draw_records.append({
                        "draw_id": str(row.draw_id),
                        "date": row.date.strftime("%Y-%m-%d"),
                        "main_numbers": [int(getattr(row, f"n{i}")) for i in range(1, 6 if is_535 else 7)],
                        "special": special_num,
                    })
                def build_from_history(history):
                    if is_535:
                        return generate_power535_tickets(history, count=tickets_per_draw)
                    history_draws = [item["main_numbers"] for item in history]
                    history_flat = [number for draw in history_draws for number in draw]
                    history_freq = frequency_table(history_flat, universe)
                    history_gaps = gap_table(history_draws, universe)
                    ranked_history = score_candidates(history_freq, history_gaps, universe, universe)
                    generated = make_sets(ranked_history, count=6, sets=tickets_per_draw)
                    return [
                        [int(value) for value in item["Bộ số"].split(" - ")]
                        for item in generated
                    ]
                with st.spinner(f"Đang chạy kiểm định ngoài mẫu trên lịch sử {selected}..."):
                    summary, detail = rolling_backtest(
                        draw_records, build_from_history,
                        min_history=history_limit, history_window=None, game=selected
                    )
                st.caption(f"Đã kiểm định {summary['tested_draws']:,} kỳ, tổng {summary['total_tickets']:,} bộ vé.")
                if is_535:
                    summary_rows = [
                        {"Hạng giải": "Jackpot", "Số lượt": summary["jackpot"]},
                        {"Hạng giải": "Giải nhất", "Số lượt": summary["first"]},
                        {"Hạng giải": "Giải nhì", "Số lượt": summary["second"]},
                        {"Hạng giải": "Giải ba", "Số lượt": summary["third"]},
                        {"Hạng giải": "Giải tư", "Số lượt": summary["fourth"]},
                        {"Hạng giải": "Giải năm", "Số lượt": summary["fifth"]},
                        {"Hạng giải": "Khuyến khích", "Số lượt": summary["encouragement"]},
                        {"Hạng giải": "Không trúng", "Số lượt": summary["no_prize"]},
                    ]
                else:
                    summary_rows = [
                        {"Hạng giải": ("Jackpot 1" if selected == "POWER655" else "Jackpot"), "Số lượt": summary["jackpot1"] + summary.get("jackpot", 0)},
                        {"Hạng giải": "Jackpot 2", "Số lượt": summary["jackpot2"]},
                        {"Hạng giải": "Giải nhất", "Số lượt": summary["first"]},
                        {"Hạng giải": "Giải nhì", "Số lượt": summary["second"]},
                        {"Hạng giải": "Giải ba", "Số lượt": summary["third"]},
                        {"Hạng giải": "Không trúng", "Số lượt": summary["no_prize"]},
                    ]
                summary_df = pd.DataFrame(summary_rows)
                st.dataframe(summary_df, use_container_width=True, hide_index=True)
                st.dataframe(pd.DataFrame(detail).tail(100), use_container_width=True, hide_index=True)
                if is_535 and detail:
                    st.markdown(f"#### Xem {tickets_per_draw} vé máy tự tạo")
                    st.caption("Mặc định hiển thị vé cho kỳ tiếp theo. Có thể chọn một kỳ đã quay để xem lại vé kiểm định lịch sử.")
                    backtest_labels = [f"Kiểm định #{item['draw_id']} · {item['date']}" for item in detail]
                    next_draw_id = str(int(draw_records[-1]["draw_id"]) + 1).zfill(5)
                    future_label = f"KỲ TIẾP THEO #{next_draw_id} · CHƯA QUAY"
                    ticket_view_options = [future_label] + backtest_labels
                    chosen_ticket_view = st.selectbox(
                        "Chọn kỳ muốn xem vé",
                        ticket_view_options,
                        index=0,
                        key="power535_backtest_ticket_draw"
                    )
                    if chosen_ticket_view == future_label:
                        historical_rows = draw_records
                        shown_tickets = build_from_history(historical_rows)
                        st.caption(f"Vé dự kiến cho kỳ #{next_draw_id}, được tạo từ toàn bộ {len(draw_records)} kỳ đã có đến #{draw_records[-1]['draw_id']}. Kỳ này chưa có kết quả quay.")
                        ticket_rows = [{
                            "Vé": i,
                            "5 số chính": " – ".join(f"{int(n):02d}" for n in ticket["main_numbers"]),
                            "Số đặc biệt": f"{int(ticket['special']):02d}",
                        } for i, ticket in enumerate(shown_tickets, 1)]
                        st.dataframe(pd.DataFrame(ticket_rows), use_container_width=True, hide_index=True)
                    else:
                        chosen_backtest = detail[backtest_labels.index(chosen_ticket_view)]
                        target_index = next(i for i, item in enumerate(draw_records) if item["draw_id"] == chosen_backtest["draw_id"])
                        historical_rows = draw_records[:target_index]
                        shown_tickets = build_from_history(historical_rows)
                        ticket_rows = [{
                            "Vé": i,
                            "5 số chính": " – ".join(f"{int(n):02d}" for n in ticket["main_numbers"]),
                            "Số đặc biệt": f"{int(ticket['special']):02d}",
                        } for i, ticket in enumerate(shown_tickets, 1)]
                        st.dataframe(pd.DataFrame(ticket_rows), use_container_width=True, hide_index=True)
                        actual = draw_records[target_index]
                        st.caption("Kết quả thực tế: " + " – ".join(f"{n:02d}" for n in actual["main_numbers"]) + f" | Đặc biệt: {actual['special']:02d}")
                st.download_button(
                    "Tải kết quả kiểm định CSV",
                    pd.DataFrame(detail).to_csv(index=False).encode("utf-8-sig"),
                    f"{selected.lower()}_rolling_backtest.csv", "text/csv"
                )
                st.warning("Kết quả kiểm định là phép đo lịch sử, không chứng minh thuật toán dự đoán được kết quả tương lai hoặc làm tăng xác suất trúng.")
except Exception as exc:
    st.error(f"Không đọc được dữ liệu Vietlott: {exc}")
    st.info("Kiểm tra kết nối nguồn dữ liệu hoặc định dạng theo data/vietlott_template.csv.")
