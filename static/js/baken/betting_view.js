/**
 * 状態実体を受け取り、画面表示へ投影する描画担当
 */
export class 馬券購入画面描画 {
    constructor(検討状態, 予定買い目) {
        this.検討状態 = 検討状態;
        this.予定買い目 = 予定買い目;

        this.要素_dict = {
            券種タブ領域: document.getElementById("券種タブ領域"),
            方式選択バー: document.getElementById("方式選択バー"),
            案内表示欄: document.getElementById("案内表示欄"),
            出走表見出し行: document.getElementById("出走表見出し行"),
            出走表本体: document.getElementById("出走表本体"),
            選択状況表示欄: document.getElementById("選択状況表示欄"),
            単価入力欄: document.getElementById("単価入力欄"),
            点数表示欄: document.getElementById("点数表示欄"),
            小計表示欄: document.getElementById("小計表示欄"),
            買い目追加ボタン: document.getElementById("買い目追加ボタン"),
            購入予定一覧領域: document.getElementById("購入予定一覧領域"),
            合計金額表示欄: document.getElementById("合計金額表示欄"),
            購入データ送信欄: document.getElementById("購入データ送信欄"),
            購入確定ボタン: document.getElementById("購入確定ボタン"),
        };

        this.bind_操作イベント();
        this.検討状態.add_変更通知((_, 構造変更あり) => this.render_検討画面(構造変更あり));
        this.予定買い目.add_変更通知(() => this.render_予定買い目());

        this.render_検討画面(true);
        this.render_予定買い目();
    }

    bind_操作イベント() {
        this.要素_dict.券種タブ領域.addEventListener("click", (e) => {
            if (!e.target.classList.contains("js_券種タブ")) return;
            this.検討状態.券種変更(Number(e.target.dataset.code));
        });

        this.要素_dict.方式選択バー.addEventListener("click", (e) => {
            if (!e.target.classList.contains("js_方式タブ")) return;
            this.検討状態.方式変更(e.target.dataset.mode);
        });

        this.要素_dict.出走表見出し行.addEventListener("click", (e) => {
            if (!e.target.classList.contains("js_列操作ボタン")) return;
            const 列_idx = parseInt(e.target.dataset.col, 10);
            if (e.target.dataset.action === "all") {
                this.検討状態.列一括選択(列_idx);
            } else if (e.target.dataset.action === "clear") {
                this.検討状態.列クリア(列_idx);
            }
        });

        this.要素_dict.出走表本体.addEventListener("click", (e) => {
            const セル = e.target.closest(".js_選択セル");
            if (!セル) return;
            const 列_idx = parseInt(セル.dataset.col, 10);
            const 対象番号 = parseInt(セル.dataset.target, 10);
            this.検討状態.番号選択切替(列_idx, 対象番号);
        });

        this.要素_dict.単価入力欄.addEventListener("input", (e) => {
            this.検討状態.単価更新(e.target.value);
        });

        this.要素_dict.買い目追加ボタン.addEventListener("click", async () => {
            const 明細 = this.検討状態.create_明細データ();
            if (!明細) return;

            const oddsUrl = this.要素_dict.購入予定一覧領域.dataset.oddsUrl;
            const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]")?.value ?? "";
            try {
                const res = await fetch(oddsUrl, {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken,
                    },
                    body: JSON.stringify({
                        券種コード: 明細.券種コード,
                        方式コード: 明細.方式コード,
                        選択番号: 明細.選択番号,
                        単価: 明細.単価,
                    }),
                });
                if (res.ok) {
                    const data = await res.json();
                    明細.オッズ表示 = data.odds_text ?? "-";
                }
            } catch {
                明細.オッズ表示 = "-";
            }

            this.予定買い目.追加(明細);
            this.検討状態.選択初期化();
        });

        this.要素_dict.購入予定一覧領域.addEventListener("click", (e) => {
            if (!e.target.classList.contains("js_削除ボタン")) return;
            const 削除_idx = parseInt(e.target.dataset.idx, 10);
            this.予定買い目.削除(削除_idx);
        });
    }

    render_検討画面(構造変更あり) {
        this.sync_タブ状態();

        if (構造変更あり) {
            this.要素_dict.案内表示欄.textContent = this.検討状態.案内文;
            this.build_出走表列();
        }

        this.render_選択表示();
        this.render_集計パネル();
    }

    sync_タブ状態() {
        const { 選択中券種, 選択中方式 } = this.検討状態;

        document.querySelectorAll(".js_券種タブ").forEach((btn) => {
            btn.classList.toggle("状態_選択中", Number(btn.dataset.code) === 選択中券種.券種コード);
        });

        this.要素_dict.方式選択バー.hidden = !選択中券種.方式選択対象;

        document.querySelectorAll(".js_方式タブ").forEach((btn) => {
            btn.classList.toggle("状態_選択中", btn.dataset.mode === 選択中方式);
        });
    }

    /**
     * 券種や方式が切り替わったときだけテーブルの列構造を組み直す
     */
    build_出走表列() {
        const { 列定義_list, 選択中券種 } = this.検討状態;

        const 選択列_HTML = 列定義_list
            .map((列, idx) => {
                const 全通り無効 = 列.軸限定 ? "disabled" : "";
                return `
                    <th class="馬券購入_選択列見出し">
                        <div class="馬券購入_列タイトル">${列.見出し}</div>
                        <div class="馬券購入_列一括ボタン群">
                            <button type="button" class="馬券購入_列操作小ボタン js_列操作ボタン" data-action="all" data-col="${idx}" ${全通り無効}>全通り</button>
                            <button type="button" class="馬券購入_列操作小ボタン js_列操作ボタン" data-action="clear" data-col="${idx}">クリア</button>
                        </div>
                    </th>
                `;
            })
            .join("");

        this.要素_dict.出走表見出し行.innerHTML = `
            <tr>
                <th>枠</th>
                <th>馬番</th>
                <th>馬名</th>
                <th class="共通_補助情報列">性齢</th>
                <th class="共通_補助情報列">斤量</th>
                <th class="共通_補助情報列">脚質</th>
                ${選択列_HTML}
                <th>単勝オッズ</th>
                <th>人気</th>
            </tr>
        `;

        this.要素_dict.出走表本体.querySelectorAll("tr").forEach((tr) => {
            tr.querySelectorAll(".js_選択セル").forEach((セル) => セル.remove());

            const 対象番号 = parseInt(
                選択中券種.枠連対象 ? tr.dataset.bracket : tr.dataset.number,
                10
            );
            const 挿入基準セル = tr.querySelector(".js_選択列挿入基準");

            列定義_list.forEach((_, idx) => {
                const セル = document.createElement("td");
                セル.className = "馬券購入_選択セル js_選択セル";
                セル.dataset.col = idx;
                セル.dataset.target = 対象番号;
                セル.innerHTML = '<span class="馬券購入_マーク枠 js_マーク枠"></span>';
                tr.insertBefore(セル, 挿入基準セル);
            });
        });
    }

    /**
     * 普段のクリック時は既存セルの記号と見た目だけ書き換える
     */
    render_選択表示() {
        const { 列定義_list, 列別選択_list } = this.検討状態;

        this.要素_dict.出走表本体.querySelectorAll(".js_選択セル").forEach((セル) => {
            const 列_idx = parseInt(セル.dataset.col, 10);
            const 対象番号 = parseInt(セル.dataset.target, 10);
            const 列定義 = 列定義_list[列_idx];
            const 選択判定 = 列別選択_list[列_idx]?.includes(対象番号) ?? false;

            const マーク枠 = セル.querySelector(".js_マーク枠");
            マーク枠.textContent = 選択判定 ? "✓" : "";
            マーク枠.classList.toggle("状態_選択済み", 選択判定 && !列定義.軸限定);
            マーク枠.classList.toggle("状態_軸選択済み", 選択判定 && 列定義.軸限定);
        });
    }

    render_集計パネル() {
        const { 列定義_list, 列別選択_list, 選択中券種 } = this.検討状態;
        const 単位 = 選択中券種.枠連対象 ? "枠" : "";

        this.要素_dict.選択状況表示欄.innerHTML = 列定義_list
            .map((列, idx) => {
                const 選択_list = 列別選択_list[idx] ?? [];
                const 番号文字列 =
                    選択_list.length > 0 ? 選択_list.map((n) => `${n}${単位}`).join(", ") : "未選択";
                return `<div class="馬券購入_選択状況行"><strong>${列.見出し}：</strong>${番号文字列}</div>`;
            })
            .join("");

        const { 点数, 小計 } = this.検討状態.get_現在集計();
        this.要素_dict.点数表示欄.textContent = 点数;
        this.要素_dict.小計表示欄.textContent = 小計.toLocaleString();
        this.要素_dict.買い目追加ボタン.disabled = 点数 === 0;
    }

    render_予定買い目() {
        const { 明細_list, 合計金額 } = this.予定買い目;

        if (明細_list.length === 0) {
            this.要素_dict.購入予定一覧領域.innerHTML =
                '<div class="馬券購入_未選択案内">まだ買い目が追加されていません</div>';
            this.要素_dict.合計金額表示欄.textContent = "0";
            this.要素_dict.購入データ送信欄.value = "[]";
            this.要素_dict.購入確定ボタン.disabled = true;
            return;
        }

        this.要素_dict.購入予定一覧領域.innerHTML = 明細_list
            .map(
                (明細, idx) => `
                <div class="馬券購入_購入明細行">
                    <div>
                        <strong>[${明細.券種名} / ${明細.方式名}]</strong> ${明細.選択表示}<br>
                        <span class="馬券購入_購入明細内訳">${明細.点数}点 × ${明細.単価.toLocaleString()}円 ＝ ${明細.小計.toLocaleString()}円 ／ 想定倍率：<strong>${明細.オッズ表示 ?? "-"}</strong></span>
                    </div>
                    <button type="button" class="馬券購入_削除ボタン js_削除ボタン" data-idx="${idx}">削除</button>
                </div>
            `
            )
            .join("");

        this.要素_dict.合計金額表示欄.textContent = 合計金額.toLocaleString();
        this.要素_dict.購入データ送信欄.value = JSON.stringify(明細_list);
        this.要素_dict.購入確定ボタン.disabled = false;
    }
}
