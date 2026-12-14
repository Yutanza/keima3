/**
 * 方式ごとの画面構造定義
 */
export const 方式規則_dict = {
    single: {
        名称: "通常",
        build_列定義: () => [{ 見出し: "選択", 軸限定: false }],
        build_初期選択: () => [[]],
        generate_案内文: (券種) => `${券種.券種名}：購入する馬を選択してください。`,
    },
    formation: {
        名称: "通常／フォーメーション",
        build_列定義: (券種) =>
            Array.from({ length: 券種.選択数 }, (_, idx) => ({
                見出し: 券種.着順指定 ? `${idx + 1}着` : `${idx + 1}頭目`,
                軸限定: false,
            })),
        build_初期選択: (券種) => Array.from({ length: 券種.選択数 }, () => []),
        generate_案内文: () =>
            "通常／フォーメーション：各列ごとに候補を複数選択できます（「全通り」で列内一括選択）。",
    },
    nagashi: {
        名称: "ながし",
        build_列定義: (券種) => [
            { 見出し: 券種.着順指定 ? "1着軸" : "軸", 軸限定: true },
            { 見出し: 券種.着順指定 ? "2・3着相手" : "相手", 軸限定: false },
        ],
        build_初期選択: () => [[], []],
        generate_案内文: (券種) => {
            const 軸名 = 券種.着順指定 ? "1着軸" : "軸";
            const 相手名 = 券種.着順指定 ? "2・3着相手" : "相手";
            return `ながし：「${軸名}」を1頭選択し、「${相手名}」を複数選択してください。`;
        },
    },
    box: {
        名称: "ボックス",
        build_列定義: () => [{ 見出し: "ボックス", 軸限定: false }],
        build_初期選択: (_, 対象全番号_list) => [[...対象全番号_list]],
        generate_案内文: () =>
            "ボックス：選択された全頭（初期状態は全頭選択）の組み合わせを展開します。",
    },
};

/**
 * 画面プレビュー用の買い目点数（件数のみ）を算出する
 */
export function calc_買い目点数(券種情報, 選択方式, 列別選択_list) {
    if (!券種情報.方式選択対象) {
        return (列別選択_list[0] ?? []).length;
    }

    const 対象列_list = get_展開対象列(券種情報, 選択方式, 列別選択_list);
    if (!対象列_list) return 0;

    const 重複排除_set = new Set();

    if (券種情報.選択数 === 2) {
        for (const a of 対象列_list[0]) {
            for (const b of 対象列_list[1]) {
                if (a === b) continue;
                const キー = 券種情報.着順指定 || a < b ? `${a}-${b}` : `${b}-${a}`;
                重複排除_set.add(キー);
            }
        }
        return 重複排除_set.size;
    }

    if (券種情報.選択数 === 3) {
        for (const a of 対象列_list[0]) {
            for (const b of 対象列_list[1]) {
                if (a === b) continue;
                for (const c of 対象列_list[2]) {
                    if (a === c || b === c) continue;
                    const 組 = 券種情報.着順指定 ? [a, b, c] : [a, b, c].sort((x, y) => x - y);
                    重複排除_set.add(`${組[0]}-${組[1]}-${組[2]}`);
                }
            }
        }
        return 重複排除_set.size;
    }

    return 0;
}

function get_展開対象列(券種情報, 選択方式, 列別選択_list) {
    if (選択方式 === "box") {
        const 対象_list = 列別選択_list[0] ?? [];
        return Array(券種情報.選択数).fill(対象_list);
    }

    if (選択方式 === "nagashi") {
        const 軸_list = 列別選択_list[0] ?? [];
        const 相手_list = 列別選択_list[1] ?? [];
        if (軸_list.length !== 1) return null;

        const 軸番号 = 軸_list[0];
        const 有効相手_list = 相手_list.filter((番号) => 番号 !== 軸番号);
        if (有効相手_list.length < 券種情報.選択数 - 1) return null;

        return 券種情報.選択数 === 2
            ? [[軸番号], 有効相手_list]
            : [[軸番号], 有効相手_list, 有効相手_list];
    }

    if (選択方式 === "formation") {
        return 列別選択_list;
    }

    return null;
}
