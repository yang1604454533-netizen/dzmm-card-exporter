# DZMM 角色卡导出器

把 [dzmm.ai](https://www.dzmm.ai/) 上的角色导出成 **SillyTavern（酒馆）可直接导入的 v2 角色卡 PNG**。带图形界面：内嵌站点浏览器 + 悬停一键导出。

> 非官方第三方工具，与 DZMM 及其运营方无任何关联。

---

## ⚠️ 注意事项（先读这个）

**1. 仅供个人备份，不要批量搬运或二次分发**
导出的角色设定、开场白、封面图的著作权属于**原作者**。请只导出你自用、或你有权使用的内容，不要拿去二次发布、售卖或做成数据集合集。

**2. 内容为成人向（NSFW / R18）**
目标站点是成人平台，导出的卡片会包含成人内容。请确认你已满 18 岁，并在合法合规的环境下使用。

**3. 不要高频请求站点**
DZMM 有反爬保护。作者在开发过程中已经被触发过一次：先返回 `418`，然后弹出「按住拖动通道」的人机验证，整个 IP 被临时拦住一段时间。
本工具默认**一次导一张**，请保持默认节奏，**不要拿它去刷全站**。命令行的 `--delay` 默认 1.2 秒，调低会更容易被拦。

**4. 不要把 `webview_data/` 目录发给任何人**
那是内嵌浏览器的会话目录，**里面存着你的 DZMM 登录态**。同理 `config.json` 里有你的保存路径和上次用的开场白。仓库的 `.gitignore` 已经排除它们，请勿手动 add。

**5. 站点接口随时会变**
本工具依赖 DZMM 的内部接口（非公开 API）。站方一改版，抓开场白、长回复这类功能就可能失效 —— 这是正常的。欢迎提 issue，但没法保证一直可用。

**6. 关于开场白与角色设定的现实限制（务必了解，2026-12 登录态实测结论）**
- **登录后的真实情况**：`card.getForChat` 对任意公开卡只返回公开面数据（22 个键：简介、作者备注 `creatorNotes`、标签、推荐回复、语音设置、状态模板等），**不含性格/场景/系统指令/世界书**；完整卡面接口 `studio.getCharacterCard` 对他人卡返回 404「无法访问」——**这几项只对卡作者本人下发，是站方的权限设计，不是工具缺陷**。
- 但登录后能比匿名多拿到两样：**真实开场白**（`card.getQuickChatPreview` 的 `firstMessage`/`openingMessages`，不再依赖对话分享）和作者备注/推荐回复的完整内容。
- 工具会按优先级依次只读尝试 `card.getById`（rawdata）→ `card.getForChat` → `card.getQuickChatPreview` → `studio.getCharacterCard`：自己的卡可从 `studio.getCharacterCard` 拿到完整 v3 数据（性格/场景/系统指令/世界书全有）；他人卡写入公开面 + 开场白。
- **站点改版适配（2026-12 复核）**：角色页已不再内嵌 `characterData:` 块（全站改为客户端渲染），导出器改从页面标题取名称、用匿名接口 `card.getById` 取作者备注/标签/作者/封面直链——未登录也能导出公开面字段。
- **越权穷举结论（2026-12，约 60 个 tRPC 过程 + 浏览器会话复现）**：直调过程、带登录 Cookie 的浏览器抓包（聊天页/工作室页均不请求这四项，服务端内部拼装提示词）、userId 覆盖参数、`share.getResourcePreview` 分享预览、封面原图 PNG 的 tEXt 块、196 个前端 JS 分块（personality/systemPrompt/worldBook 零出现）全部确认：他人卡的性格/场景/系统指令/世界书只存在于服务端提示词拼装内部，公开面不下发，任何客户端手段都拿不到；作者本人登录自己的卡则五项齐全。
- **GUI 版**在应用内登录 dzmm.ai 后即自动生效，无需任何设置；**命令行版**需要手动传登录 Cookie：`--cookie "session=..."` 或 `--cookie-file cookie.txt`（见「命令行用法」）。未登录时 CLI 只发匿名可用的请求，不会浪费请求试注定 401 的接口。
- 拿不到时（卡被隐藏、站方改版等）直接回退公开数据（公开介绍 `creatorNotes`、标签、作者、封面 + 从完整对话分享里挖的开场白），不阻断导出；若接口有返回但解析不出任何完整设定，GUI 会把原始数据存到导出目录的 `_raw_debug/` 下便于排查。
- 导出的卡里会包含的内容是：角色名、公开角色介绍（`creatorNotes` / 页面简介）、标签、作者名、封面原图、开场白（登录后可得），以及可选的长回复要求。

**7. 别把导出的卡或截图提交进仓库**
`.gitignore` 已排除 `exported/` 和 `*.png`，请勿手动 add。

---

## 它做什么

| 功能 | 说明 |
| --- | --- |
| 内嵌站点 | 用 WebView2 内核直接打开 dzmm.ai，搜索 / 切页签 / 翻页 / 登录 全部照常可用 |
| 点图导出 | 悬停角色图浮出「导出角色卡」按钮；或 `Alt`/`Ctrl` + 点击；或开启「直接点图片即导出」后左键单击 |
| 生成真卡 | 组装成 `chara_card_v2`，base64 写进 PNG 的 `tEXt "chara"` 块，酒馆可直接拖入 |
| 自动抓开场白 | 登录后走 `card.getQuickChatPreview` 直接拿真实开场白；未登录时从「对话分享」里挖（仅限完整公开或已展开且首条为角色发言的分享） |
| 尝试抓完整设定 | 导出前通过多个只读接口拿完整卡数据（`card.getById` → `card.getForChat` → `card.getQuickChatPreview` → `studio.getCharacterCard`）：**自己的卡**登录后拿到完整 v3 数据（性格/场景/系统指令/世界书全有）；**他人卡**站方只下发公开面 + 开场白（实测 `studio.getCharacterCard` 对他人卡 404）；拿不到时自动回退公开数据，不阻断导出 |
| 长回复要求 | 把「不少于 800 字 + 描写要求」写进卡的后历史指令，导入后回复明显变长 |
| 命令行批量 | 同一个核心也能当 CLI 用：单张 / 整榜 / 整作者 |

## 快速开始

### 环境要求（第一次用先看这里）

只需要准备 **Python 3.10 或更高版本**，其他都不用装：

- **Windows 10 / 11 自带 WebView2**（Edge 内核），一般不用额外装。
- **Python 去哪下**：推荐去官网 [python.org/downloads](https://www.python.org/downloads/) 下载安装包。安装第一屏**务必勾选最下面的 `Add python.exe to PATH`** 再点 Install Now。忘了勾也没关系，启动器还会尝试用 `py -3` 启动器找到 Python。
- **不需要装 Git** 也能用（见下面方式二）。
- 依赖只有 `pywebview` 一个，**第一次双击启动器会自动联网安装**（装完以后就不装了）。`Pillow` 是可选的（只有封面不是 PNG 时才用得到）。

### Windows 方式一：下载 ZIP（推荐新手，不用装 Git）

1. 打开仓库页面 `https://github.com/yang1604454533-netizen/dzmm-card-exporter`，点绿色 **Code** 按钮 → **Download ZIP**。
2. **右键 ZIP → 全部解压**，解压到普通文件夹（例如 `D:\dzmm-card-exporter`）。
   - ⚠️ **不要不解压、直接在压缩包窗口里双击** `启动导出器.cmd`，那样旁边没有 `app.py` 和 `requirements.txt`。
3. 进入解压出来的文件夹，**双击 `启动导出器.cmd`**。
4. 第一次启动黑窗口会显示 `Installing...`，这是它在自动安装 pywebview，**不要关窗口**，装完会自动弹出图形界面。如果默认 PyPI 源超时，它会自动换清华镜像重试。

### Windows 方式二：用 Git 克隆

已安装 Git 的话，打开终端执行（注意：**把尖括号 `<` `>` 去掉**，直接复制下面的命令即可）：

```bat
cd /d D:\
git clone https://github.com/yang1604454533-netizen/dzmm-card-exporter.git
cd dzmm-card-exporter
启动导出器.cmd
```

⚠️ 不要直接在默认的 `C:\Windows\System32>` 路径下执行 `git clone`（那是系统目录，容易权限报错或把文件塞进系统目录）；也不要把命令里的 `<...>` 占位说明原样敲进去（在 cmd 里 `<` 是输入重定向符号，会报「命令语法不正确」）。

克隆下来后，以后每次也可以直接**双击 `启动导出器.cmd`** 启动。

### 手动启动

```
python -m pip install -r requirements.txt
python app.py
```

### macOS / Linux

```
chmod +x run.sh
./run.sh
```

`app.py` 会按系统自动挑窗口内核：Windows → WebView2，macOS → 系统 WebKit，Linux → GTK / Qt（Linux 需自行 `python -m pip install 'pywebview[gtk]'`）。

> ⚠️ **只有 Windows 是作者实测过的**。macOS / Linux 那条路径是按 pywebview 文档写的，没有验证过 —— 跑不通欢迎提 issue 或 PR。

### 自检（第一次跑不起来时用）

```
python app.py --selftest
```

会启动窗口、检查脚本注入是否成功、自动导出首页第一张卡，然后打印结果并关窗。

## 怎么用

窗口右下角有一个可折叠的悬浮面板：

| 控件 | 作用 |
| --- | --- |
| 保存到 / 更改 | 导出目录，默认 `%USERPROFILE%\Downloads\DZMM角色卡` |
| 直接点图片即导出 | 开启后左键单击角色图即导出；关掉则点图回到详情页 |
| 覆盖已存在 | 关闭时同名文件跳过，避免重复下载几 MB 的图 |
| 自动抓开场白 | 导出前自动去对话分享里挖开场白 |
| 抓当前页开场白 | 手动抓一次当前角色页的开场白，抓到会填进下面的输入框 |
| 写长回复要求 | 把长回复指令写进卡的 `post_history_instructions` |
| 复制要求文本 | 复制长回复文本，可粘到酒馆的全局后历史指令里 |
| 开场白输入框 | 手动覆盖；填了就优先用它，清空则回到自动抓 |
| 导出当前页角色 | 在 `/character/xxxx` 详情页上导出当前角色 |
| 打开目录 / 导出 JSON | 打开保存目录 / 只导出卡数据 JSON |
| 代理 / 测网络 | 遇到 `WinError 10054` 时用：「代理」栏可填代理端口（如 `127.0.0.1:7890`）或 `direct` 强制直连（留空为自动）；「测网络」一键检测走代理/直连哪条能连通 |

### 三种导出触发方式

1. 鼠标悬停在角色图上 → 图片右上角浮出蓝色「导出角色卡」按钮 → 点它
2. `Alt` 或 `Ctrl` + 点击图片 → 直接导出
3. 勾上「直接点图片即导出」后，普通左键点图就导出

## 命令行用法

同一个核心也能脱离界面批量跑：

```
# 单张 / 多张（URL 或纯数字 id 都行）
python dzmm_export.py 3674281 https://www.dzmm.ai/character/3689641 --out D:\cards

# 整个榜单
python dzmm_export.py --tab highest_rated_7d --out D:\cards

# 某个作者的全部卡（把下面 URL 里的作者userId换成真实 ID，不要带尖括号）
python dzmm_export.py --creator https://www.dzmm.ai/user/作者userId --out D:\cards

# id 列表文件（每行一个）
python dzmm_export.py --list ids.txt --out D:\cards

# 自动抓开场白（免登录，只对完整公开且首条为角色发言的分享有效）
python dzmm_export.py --tab newest --auto-opening --out D:\cards

# 顺带写入长回复要求
python dzmm_export.py 3674281 --long-reply --out D:\cards

# 指定网络代理（支持 127.0.0.1:7890 简写，或 --proxy direct 强制直连）
python dzmm_export.py 3674281 --proxy 127.0.0.1:7890 --out D:\cards

# 登录导出（他人卡：公开面+真实开场白；自己的卡：完整性格/场景/系统指令/世界书）
# Cookie 获取：浏览器登录 dzmm.ai → F12 → Network → 刷新 → 点任意 /api/ 请求
# → Request Headers 里把 Cookie 整行复制出来
python dzmm_export.py 3674281 --cookie "session=..." --out D:\cards
python dzmm_export.py --tab newest --cookie-file cookie.txt --out D:\cards
```

> 登录与否的区别：不传 Cookie 时只能拿到公开介绍、标签、作者、封面等公开数据，开场白还要靠对话分享；传了 Cookie 后工具会走登录接口（`card.getForChat`、`card.getQuickChatPreview` 等），把真实开场白、作者备注、推荐回复写进卡里。每张卡会多 2~3 个只读请求，属正常现象。

榜单可选值：`newest` `games` `highest_rated_1d` `highest_rated_7d` `highest_rated_30d` `highest_rated_all` `competition` 等。

## 工作原理

### 为什么网页上的图不能直接拖进酒馆

1. 页面上的图是 CDN 转出来的 **WebP**（`?format=webp`），右键另存得到 `.webp`，酒馆不认。
2. 把 URL 换成原始对象直链 `/storage/v1/object/public/` 拿到的是真 PNG，**但里面没有任何 `tEXt` 文本块** —— 实测 44 张卡图，`chara` / `ccv3` 块数量为 **0**。
3. 它们是**封面图**，不是角色卡。所以直接拖进酒馆必然报「无效的角色卡文件」。

本工具的做法：从 `/character/{id}` 的页面负载里取 `characterData`（角色名 / 角色介绍 / 标签 / 作者 / 封面），按 `chara_card_v2` 组装 JSON，写进 PNG 的 `tEXt "chara"` 块。

### 开场白是怎么挖到的

1. 站点 `firstMes` 字段为空，工具改从该卡的「对话分享」列表（`card.getPageSections`）里取 `shareCode`，读取分享页 `/share/{shareCode}`。
2. 分享页的内嵌数据里带有结构化的 `checkpoint`（含 `messages` 列表、每条消息的 `role`、以及 `has_more_messages` / `total_messages`）。工具直接读这份结构化数据，不依赖页面 HTML 标签顺序。
3. **严格的判定规则（防止抓错）**：
   - `has_more_messages` 为真（说明前面还有隐藏消息、当前只是末尾预览）→ 绝不把第一条可见消息当开场白；
   - 免登录侧只能直接确认 `has_more_messages` 为假的完整分享；其中第 1 条 `role` 必须是 `assistant`（角色发言）才采纳；
   - 如果完整分享的第 1 条就是 `user`（用户发言），说明这段分享从用户消息开始、本身不含开场白，**直接跳过**，不会拿它后面的 AI 回复冒充；
   - 剩余有更早消息的长分享交给前端：已登录时优先直接同源调用 `checkpoint.getFullContent` 拉取完整对话再按同样规则判断，接口不可用时回退到同源 `<iframe>` 展开。
4. 注意：站点对查看分享全文有**账号类型与每日次数限制**（未登录/游客返回「请登录后查看全文」，普通账号超出当日上限返回 `limitReached`），遇到限制时会提示并先用空开场白导出。

### 为什么导入酒馆后回复变短

**角色卡只带人设，不带输出规则。** 站上的长回复来自它的「预设」（`dzmm.ai/presets` 的预设市场），你只导入角色卡，等于只有人设，所以回复会变短。

本工具默认把一段「长回复要求」写进卡的 `post_history_instructions` —— 提示词里位置最靠后、权重最高的一段，导入即生效。已经导入过的老卡，可以用面板的「复制要求文本」粘到酒馆的全局后历史指令里。

另外还要顺手检查这几处，否则加了提示词也可能没用：

| 检查项 | 在哪 | 怎么设 |
| --- | --- | --- |
| **回复长度上限** | 生成设置 → Response (tokens) | 只有 150~300 会被**硬截断**，调到 **800~1500** |
| **停止字符串** | Stop Strings | 多出一条像 `###` 的就会把长回复从中间切断，清空试试 |
| **上下文长度** | Context Size | 太高会把角色设定挤出去，太低记不住剧情，**6k~16k** 较稳 |
| **模型** | 连接设置 | 小模型天然话少，换 Claude 系 / DeepSeek / Gemini |
| **temperature** | 生成设置 | 太低会一句话说完就停，**0.6~1.0** 比较能展开 |

面板上的「复制要求文本」可以直接取到写进卡里的那段要求，方便粘到酒馆的全局后历史指令。

## 常见问题

**Q：导出的卡里性格、场景、对话示例、系统指令、世界书都是空的？**
A：这是**站方的权限设计**（2026-12 实测确认）：这几项存在创作者的卡面 JSON（`chara_card_v3` 的 `data`）里，只对卡作者本人下发——完整卡面接口 `studio.getCharacterCard` 对他人卡返回 403/404「无法访问」，聊天页接口 `card.getForChat` 对任何卡（含登录用户）都只给公开面。所以：**他人卡的这几项谁导出都是空的**，登录只是多给你真实开场白和完整作者备注；**自己的卡**用本人账号登录（GUI 应用内登录或 CLI `--cookie`）即可拿全五项。他人卡其余全部公开字段（推荐回复、状态模板、图片信息、作者主题等）会写进 `extensions.dzmm.meta`，不算丢数据。如果导出自己的卡仍为空，检查 `_raw_debug/` 里的原始返回并确认登录的是卡的作者账号。

**Q：导出的卡里没有开场白？**
A：登录后（GUI 应用内登录，或 CLI `--cookie`）工具会直接走 `card.getQuickChatPreview` 拿真实开场白，基本都能拿到。拿不到的情况：未登录/未传 Cookie；或这张卡没有公开数据（隐藏卡等）。未登录时开场白只能从「对话分享」里找：只采纳完整公开（或已展开）且第 1 条为角色发言的分享，分享从用户发言开始或长分享超次数限制时留空（留空比填错强）。

**Q：双击 `启动导出器.cmd` 闪退 / 一闪而过怎么办？**
A：
1. 先确认你拿到的是**最新版**的 `启动导出器.cmd`。旧版在没装 pywebview 时，`if (...)` 块里有一句带未转义括号的 `echo`，会导致 cmd 直接报「`... was unexpected at this time` / `此时不应有 ...`」退出（退出码 255），窗口瞬间关闭来不及显示任何字。
2. 新版启动器在任何报错时都会 `pause` 停在原地。如果还是一闪而过，请在文件夹地址栏输入 `cmd` 回车，手动运行 `启动导出器.cmd`，把黑窗口里的完整报错截图发到 issue。

**Q：运行 `git clone` 提示「命令语法不正确」？**
A：多半是把 README 里的占位符写成了带 `<` 的命令（例如 `git clone <D:\`）。`<` 在 cmd 里是重定向符号，会直接导致语法错误。不会用 git 就直接用上面的「方式一：下载 ZIP」，完全不需要敲命令。

**Q：启动时弹出 Microsoft Store（微软商店）？**
A：你运行到了 Windows 自带的 `python.exe` 商店占位程序（在 `WindowsApps` 目录下）。最新版 `启动导出器.cmd` 会自动跳过这个占位程序、优先找 `py -3` 启动器；如果提示找不到 Python，请去 [python.org/downloads](https://www.python.org/downloads/) 安装正式版（微软商店版也可以，但官网版更稳）。

**Q：提示 `pip install failed` / `Failed to install pywebview`？**
A：通常是网络连不上默认 PyPI。新版启动器会自动换清华镜像重试一次；如果还失败，请检查网络/代理后重试，或手动执行：

```bat
py -3 -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
```

**Q：导出提示 `URLError: <urlopen error [WinError 10054] 远程主机强迫关闭了一个现有的连接>` 怎么办？**
A：`10054` 是**网络连接被中途掐断**，不是 Python 少装了库，也不是某张卡坏了。最常见的原因：

- 封面图存在另一个域名 `pxlorbit.com`（角色页是 `www.dzmm.ai`）。你的代理只让 `dzmm.ai` 走了代理，封面域名 `pxlorbit.com` 却走了直连，或者代理节点中途断流 → 页面能打开、导出封面被重置。
- **中途开/关代理但软件还在用旧设置**：Python 自带的 `urllib.request.urlopen` 会把第一次请求的代理设置缓存到进程结束，你后来打开代理它也不知道。新版已改为**每次请求实时读取最新代理**，开关或切换代理后直接重试即可，不用重启软件。

新版工具本身会自动做多路重试：**系统代理（Python）→ 系统代理（Windows 原生 `curl.exe`）→ 直连（Python）→ 直连（curl）**，任意一条能通就会直接导出成功。

如果自动重试后还是失败，按下面 3 步自助排查（都在右下角悬浮面板里操作）：

1. 点面板底部的 **「测网络」** 按钮，日志里会显示 `系统代理` 和 `直连` 哪条是 `OK`、哪条报错：
   - **直连 OK、代理失败**：在「代理」栏填 `direct` 回车（强制直连），再导出。
   - **代理 OK、直连失败** 或两条都失败但你确定代理软件是开着的：在「代理」栏手动填你的代理软件本地端口，例如 `127.0.0.1:7890`（Clash 默认混合端口常见 `7890`，v2rayN 常见 `10808`/`10809`，以你代理软件设置里写的「端口 / 混合端口」为准；只填 `127.0.0.1:端口` 即可，不用输 `http://`）。填完回车保存，点「测网络」确认「指定代理」变成 OK 再导出。
2. 如果你用的是**浏览器插件代理**（如 SwitchyOmega）而没开系统代理，Python 和软件读不到浏览器插件的代理，请在面板「代理」栏手动填代理端口。
3. 还不行的话，切换一个代理节点再点「测网络」，把面板日志里的完整报错截图发出来反馈。

**Q：提示 `418` 或者弹出拖动验证？**
A：触发反爬了。停一会儿，用你自己的浏览器打开 dzmm.ai 把验证拖完（IP 会临时放行）。之后请放慢节奏，不要批量刷。

**Q：抓开场白一直失败？**
A：先确认是否已在窗口里登录；另外不是每张卡都有可用的对话分享。

**Q：卡导入酒馆后回复很短？**
A：见上面「为什么导入酒馆后回复变短」，重点查 `Response (tokens)` 上限是不是只有一两百。

**Q：导出的卡能直接在酒馆用吗？**
A：可以。导出的就是标准 `chara_card_v2` PNG，拖进酒馆即可。

**Q：支持 macOS / Linux 吗？**
A：代码跨平台，也给了 `run.sh`，但作者只在 Windows 实测过。

## 已知限制

- 性格、场景、对话示例、系统指令、世界书只对**卡作者本人**下发（实测：`studio.getCharacterCard` 对他人卡 403/404，且其 `id` 入参必须是数字；`card.getForChat` 对他人卡只给公开面）；他人卡的这几项无论是否登录都拿不到，作者本人登录后可拿全自己卡
- 他人卡能拿到的全部字段都会写进导出结果：公开面 22 键里的简介、作者备注、标签、推荐回复（`suggestedReplies`）、状态模板（`statusTemplate`）、图片信息、作者主题/自定义 CSS、推荐模型等，统一放在 `extensions.dzmm.meta` 里，酒馆不显示但数据完整保留
- 他人卡的开场白需要登录（`card.getQuickChatPreview`）；未登录时只能靠对话分享挖
- 站点接口非公开，改版即失效
- 内嵌浏览器与系统浏览器**不共享登录态**（数据在本地 `webview_data/`）
- 打码/敏感的卡也能正常导出（走原始对象直链，不需要 `ciat` 令牌）
- 不做去水印、不做内容审核、不做批量并发

## 目录结构

```
app.py            图形界面主程序（pywebview + WebView2）
inject.js         注入到站点的脚本（找角色 id / 悬停按钮 / 点击拦截 / 悬浮面板）
dzmm_export.py    取数 + 组装 v2 卡 + 写 PNG 的核心，也能当 CLI 用
启动导出器.cmd     Windows 一键启动（首次自动装依赖）
run.sh            macOS / Linux 启动
```

运行期会生成 `config.json`、`webview_data/`、`exported/`，均已 gitignore。

## 免责声明

本项目为非官方第三方工具，与 DZMM 及其运营方无任何关联。
仅供个人学习与个人数据备份使用。使用者需自行承担因使用本工具产生的一切后果，包括但不限于违反目标站点服务条款、账号受限、以及导出内容的版权问题。
请勿用于批量抓取、二次分发或任何商业用途。
