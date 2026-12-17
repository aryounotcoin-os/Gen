# PRIME GOD — Telegram Bot version

Tomar Termux-er `GEN.py` ke Telegram bot banano hoise. Ekhon Terminal-e
region/count type na kore Telegram-e button chaplei account generate hobe,
result text + `.txt` file hishebe chat-e asbe.

**Ekta jinish bujhe nao:** bot Telegram-er vitore nije nije chole na.
`bot.py` jekhane run korba (Termux / PC / VPS) sei jayga online thaklei
bot reply dibe. 24/7 chaile VPS ba always-on PC lagbe. Termux-e chalale
phone-e Termux open/online thaka lagbe.

## 1. BotFather theke bot banao

1. Telegram-e **@BotFather** open koro
2. `/newbot` pathao, bot-er name ar username dao (username `bot` diye shesh hote hobe)
3. BotFather ekta **token** dibe — eta karo sathe share koro na, chat-eo pathaio na

## 2. Config boshao

`.env.example` file-ta copy kore `.env` banao, tarpor edit koro:

```
BOT_TOKEN=ekhane_botfather_er_token
ALLOWED_USER_IDS=
MAX_ACCOUNTS=20
```

`ALLOWED_USER_IDS` prothome khali rakho. Bot run kore Telegram-e `/id`
pathale tomar ID dekhabe. Sei ID-ta `.env`-e bosiye bot restart koro:

```
ALLOWED_USER_IDS=123456789
```

Ekadhik manushke allow korte chaile comma diye dao: `111111,222222`
Allowed list-e na thakle keu generate korte parbe na — bot private thakbe.

## 3. Run koro

### Termux

```bash
pkg install python
cd telegram-guest-bot
pip install -r requirements.txt
python bot.py
```

### PC / VPS (Linux)

```bash
cd telegram-guest-bot
pip install -r requirements.txt
python3 bot.py
```

VPS-e 24/7 chalate chaile `screen` / `tmux` / systemd service use koro,
jate terminal bondho korleo bot chole.

## 4. Telegram-e use koro

| Command  | Kaj                                    |
|----------|----------------------------------------|
| `/start` | Region (BD/IND) select kore shuru      |
| `/gen`   | Same generate menu                     |
| `/cancel`| Cholti generation bondho               |
| `/id`    | Tomar Telegram user ID                 |
| `/help`  | Help                                   |

Flow: `/start` → 🇧🇩 BD ba 🇮🇳 IND button → count button (1/5/10/20)
ba nije number likhe pathao → progress live dekhabe → sheshe
`uid:password` list + `.txt` file asbe.

## Files

- `bot.py` — main bot (original generator logic shoho)
- `requirements.txt` — sudhu `requests` lage
- `.env` — tomar token + allowed IDs (nije banate hobe, share koro na)
- `guest_accounts.json` / `guest_accounts.txt` — generate kora sob account
  ager motoi bot-er folder-e save hobe

## Notes

- Ekbare max 20 ta (`.env`-e `MAX_ACCOUNTS` diye 50 porjonto barano jay).
  Beshi chaile koyekbar run koro.
- Ekjon user ekbare ekta-i generation chalate parbe, onno allowed
  user-ra ek-i somoy chalate parbe.
- Token leak hole BotFather-e `/revoke` diye notun token nao.
