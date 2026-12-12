import { 方式規則_dict, calc_買い目組み合わせ } from "./betting_rules.js";

/**
 * 現在の買い目検討状態を唯一の真実として保持する実体器
 */
export class 買い目検討状態 {
    constructor(券種定義_list, 出走馬_list) {
        this.券種定義_list = 券種定義_list;
        this.全馬番_list = 出走馬_list.map((馬) => 馬.馬番);
        this.全枠番_list = Array.from(new Set(出走馬_list.map((馬) => 馬.枠))).sort((a, b) => a - b);

        this.選択中券種 = 券種定義_list[0];
        this.選択中方式 = this.選択中券種.方式選択対象 ? "formation" : "single";
        this.単価 = 100;
        this.列定義_list = [];
        this.列別選択_list = [];
        this.通知先_list = [];

        this.列構成再構築();
    }

    add_変更通知(通知処理) {
        this.通知先_list.push(通知処理);
    }

    notify_変更(構造変更あり = false) {
        for (const 通知処理 of this.通知先_list) {
            通知処理(this, 構造変更あり);
        }
    }

    get 対象全番号_list() {
        return this.選択中券種.枠連対象 ? this.全枠番_list : this.全馬番_list;
    }

    get 案内文() {
        return 方式規則_dict[this.選択中方式].generate_案内文(this.選択中券種);
    }

    券種変更(券種コード) {
        const 対象券種 = this.券種定義_list.find((券) => 券.券種コード === Number(券種コード));
        if (!対象券種) return;

        this.選択中券種 = 対象券種;
        if (this.選択中券種.方式選択対象) {
            if (this.選択中方式 === "single") this.選択中方式 = "formation";
        } else {
            this.選択中方式 = "single";
        }

        this.列構成再構築();
        this.notify_変更(true);
    }

    方式変更(方式コード) {
        if (!this.選択中券種.方式選択対象 || !方式規則_dict[方式コード]) return;
        this.選択中方式 = 方式コード;
        this.列構成再構築();
        this.notify_変更(true);
    }

    列構成再構築() {
        const 規則 = 方式規則_dict[this.選択中方式];
        this.列定義_list = 規則.build_列定義(this.選択中券種);
        this.列別選択_list = 規則.build_初期選択(this.選択中券種, this.対象全番号_list);
    }

    番号選択切替(列_idx, 対象番号) {
        const 列定義 = this.列定義_list[列_idx];
        if (!列定義) return;

        if (列定義.軸限定) {
            const 選択判定 = this.列別選択_list[列_idx].includes(対象番号);
            this.列別選択_list[列_idx] = 選択判定 ? [] : [対象番号];
            if (!選択判定 && this.列別選択_list[1]) {
                this.列別選択_list[1] = this.列別選択_list[1].filter((番号) => 番号 !== 対象番号);
            }
            this.notify_変更(false);
            return;
        }

        // ながし方式の相手列は、軸と同じ番号を選べない
        if (this.選択中方式 === "nagashi" && 列_idx === 1 && this.列別選択_list[0].includes(対象番号)) {
            return;
        }

        const 現在_list = this.列別選択_list[列_idx];
        const 位置_idx = 現在_list.indexOf(対象番号);
        if (位置_idx >= 0) {
            現在_list.splice(位置_idx, 1);
        } else {
            現在_list.push(対象番号);
            現在_list.sort((a, b) => a - b);
        }

        this.notify_変更(false);
    }

    列一括選択(列_idx) {
        const 列定義 = this.列定義_list[列_idx];
        if (!列定義 || 列定義.軸限定) return;

        if (this.選択中方式 === "nagashi" && 列_idx === 1) {
            const 軸番号 = this.列別選択_list[0][0];
            this.列別選択_list[1] = this.対象全番号_list.filter((番号) => 番号 !== 軸番号);
        } else {
            this.列別選択_list[列_idx] = [...this.対象全番号_list];
        }

        this.notify_変更(false);
    }

    列クリア(列_idx) {
        if (!this.列別選択_list[列_idx]) return;
        this.列別選択_list[列_idx] = [];
        this.notify_変更(false);
    }

    選択初期化() {
        if (this.選択中方式 === "box") return;
        this.列別選択_list = this.列別選択_list.map(() => []);
        this.notify_変更(false);
    }

    単価更新(入力値) {
        this.単価 = Math.max(100, parseInt(入力値 || "0", 10) || 100);
        this.notify_変更(false);
    }

    get_現在集計() {
        const 組み合わせ_list = calc_買い目組み合わせ(
            this.選択中券種,
            this.選択中方式,
            this.列別選択_list
        );
        const 点数 = 組み合わせ_list.length;
        return {
            組み合わせ_list,
            点数,
            単価: this.単価,
            小計: 点数 * this.単価,
        };
    }

    create_明細データ() {
        const { 組み合わせ_list, 点数, 単価, 小計 } = this.get_現在集計();
        if (点数 === 0) return null;

        const 買い目表示 =
            点数 > 6
                ? `${組み合わせ_list.slice(0, 6).join(", ")} ...他${点数 - 6}点`
                : 組み合わせ_list.join(", ");

        return {
            券種コード: this.選択中券種.券種コード,
            券種名: this.選択中券種.券種名,
            方式コード: this.選択中方式,
            方式名: 方式規則_dict[this.選択中方式].名称,
            買い目_list: 組み合わせ_list,
            買い目表示,
            点数,
            単価,
            小計,
        };
    }
}

/**
 * 購入予定明細の保持と金額集計のみ担う純粋な実体器
 */
export class 予定買い目 {
    constructor() {
        this.明細_list = [];
        this.通知先_list = [];
    }

    add_変更通知(通知処理) {
        this.通知先_list.push(通知処理);
    }

    notify_変更() {
        for (const 通知処理 of this.通知先_list) {
            通知処理(this);
        }
    }

    追加(明細データ) {
        this.明細_list.push(明細データ);
        this.notify_変更();
    }

    削除(削除_idx) {
        this.明細_list.splice(削除_idx, 1);
        this.notify_変更();
    }

    get 合計金額() {
        return this.明細_list.reduce((合計, 明細) => 合計 + 明細.小計, 0);
    }
}
