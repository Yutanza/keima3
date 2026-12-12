import { 買い目検討状態, 予定買い目 } from "./betting_state.js";
import { 馬券購入画面描画 } from "./betting_view.js";

const 券種定義_list = JSON.parse(document.getElementById("ticket-types-data").textContent);
const 出走馬_list = JSON.parse(document.getElementById("horses-data").textContent);

const 検討状態 = new 買い目検討状態(券種定義_list, 出走馬_list);
const カート = new 予定買い目();

new 馬券購入画面描画(検討状態, カート);
