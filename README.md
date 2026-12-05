# 終極井字棋

人與電腦在 3×3 個小井字棋上對局。目前用視窗點棋，不需要鏡頭或機器手臂。規則與困難難度對齊 Bertholon 等人的論文 [arXiv:2006.02353](https://arxiv.org/abs/2006.02353)。

## 現在怎麼跑

在這個目錄執行：

```powershell
python play.py
```

黃框是這一手可以下的小盤，小盤左上角的數字是編號 0–8。測試：

```powershell
python -m unittest tests.test_board tests.test_strategy tests.test_ui -v
```

只需要 Python 標準函式庫。

## 規則

一盤有 9 個小盤，每個小盤 9 格，一共 81 格。一手是 `Move(field, spot)`，`field` 與 `spot` 都是 0–8，列優先：

```text
0 1 2
3 4 5
6 7 8
```

- 下在某個 `spot`，對手下一手就必須進入編號為 `spot` 的小盤。
- 小盤三連線後定案，不能再被搶走。只要還有空格，被送進去時仍要在那裡下。
- 只有目標小盤完全沒有空格時，才可以改下任何還有空格的小盤。
- 九個小盤都定案、且大盤沒有三連線時，整局和棋。

X 是先手，O 是後手。

## 程式架構

視窗直接呼叫規則與策略。影像、手臂、語音都還沒有模組。

```text
play.py              啟動視窗
ui/play.py           點棋、難度、先後手、畫面
ai/strategy.py       依難度選一步
domain/board.py      盤面、合法步、勝負
```

```text
點擊  →  UltimateBoard.is_legal / apply
              ↓
         choose_move(board, level, history)
              ↓
         再 apply，並把理由寫在視窗下方
```

各層的界線：

| 層 | 知道什麼 | 不知道什麼 |
| --- | --- | --- |
| `domain/board.py` | 81 格、該下哪一小盤、誰贏 | 滑鼠、相機、公分、難度 |
| `ai/strategy.py` | 合法步與論文策略 | 畫面與硬體 |
| `ui/play.py` | 把點擊轉成 `Move`，顯示盤面 | 規則細節 |

`UltimateBoard.apply` 是唯一改盤面的入口。非法步會丟出 `IllegalMove`，盤面維持原狀。`clone` 給策略試下，不會動到真正的盤。

### 難度

`choose_move` 回傳 `Decision(move, reason)`。

- **困難、電腦先手**：論文的必勝。先佔中央小盤的中心，之後每步都佔住被送往的小盤中心，把對手送回中央。中央下滿後，只走兩個關鍵格。測試要求 43 步以內獲勝。
- **困難、電腦後手**：論文的拖延（LBS）。第一步若不是「小盤編號等於格子編號」，或第二步沒走回對稱格，改用文中的困局反制。
- **普通**：能立刻贏大盤就贏，也會擋對手下一手必勝；其餘大約一半照策略、一半隨機。
- **簡單**：只在目前合法的空格裡隨機選。

## 之後怎麼接影像與手臂

硬體接在視窗這一層的外側，不改 `domain/board.py` 與 `ai/strategy.py`。格子編號仍是 `Move`。紙上的公分、像素座標只留在各自的實作裡。

建議新增三塊，現在都還沒有檔案：

```text
ports.py                  VisionPort、ArmPort、VoicePort
perception/reconcile.py   鏡頭讀到的盤 對上 邏輯盤
game/session.py           等人畫、核對、叫策略、叫手臂、再讀一次
```

對局時邏輯盤是權威。鏡頭只負責回答「紙上現在長什麼樣」，手臂只負責「去畫電腦選定的那一格」。

```text
人在紙上畫 X
    → VisionPort.read() 得到 81 格的觀察
    → reconcile 找出比邏輯盤多出來的那一筆
    → 合法才 UltimateBoard.apply
    → choose_move 替電腦選 O
    → ArmPort.draw(move)
    → 再讀一次，確認那一格變成 O
```

語音只做輸出：提示該下哪一小盤、這一筆不合法、誰贏了。下棋的輸入是紙上的筆畫，不是語音指令。

### 影像辨識

`VisionPort.read()` 回傳觀察，不回傳 `Move`：

- 81 格各自是空、X 或 O，並附上信心分數。
- `workspace_clear`：手或筆是否已離開畫圖區。沒離開就繼續等，也不揮臂。

`reconcile(board, observation, ignored)` 只做比對：

| 讀到的情況 | 結果 |
| --- | --- |
| 工作區還沒清空，或某格信心太低 | 等待，不改盤 |
| 和上次相同 | 等待 |
| 恰好多一個 X，而且是合法步 | 採用這手。連續讀到相同結果再採用，避免筆還在畫 |
| 多一個 O、多筆，或落在非法格 | 拒絕。該格記入 `ignored`，之後不要再把它當成新的一手 |
| 已接受的格子種類變了 | 停止，等人處理，不要猜 |

人畫錯會留下墨水，所以被拒絕的格子要記在 `ignored`，不能假裝它是空的。像素怎麼切成 81 格、模型怎麼認 X/O，都放在 `VisionPort` 的實作裡。

### 機器手臂

`ArmPort` 只收 `Move`：

- `draw(move)`：在該格畫上電腦的 O。
- `home()`：筆離開紙面，回到安全位置。

`draw` 成功之後，`session` 才對邏輯盤 `apply`。若手臂中途失敗，邏輯盤要停在「人已經下、電腦還沒下」，方便重試。畫完再讀一次鏡頭；讀回來的格子若不是 O，就停止，不要連走下一手。

第幾格對到紙上哪一個座標，由手臂實作自己的校正表負責。`domain` 不出現毫米或關節角。

### 沒有硬體時怎麼測

視窗就是現在的假輸入：人點下去等於鏡頭認定多了一個 X，電腦在畫面上畫 O 等於手臂畫完。`tests/test_ui.py` 會建立視窗並模擬點擊。之後換成真的鏡頭與手臂時，用同一組 `Move` 餵給 `UltimateBoard` 與 `choose_move`，規則測試不必重寫。
