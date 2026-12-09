# Magnolia the Waitress 
 
A Discord bot for logging orders at Tom's Diner. Tell Magnolia - the bot, lovingly named after my OC - an order with dropdown menus, track what's still open, look back through past orders, and keep track of how many times we get robbed. :D
 
Every server she's is in keeps its own orders, order history and robbery count. These will be stored locally in the same project folder as where this is ran.
 
## Features
 
- **Dropdown order builder:** pick items from category dropdowns and the order embed updates as you go. Press **Finish Order** to log it.
- **Open orders:** see every uncompleted order with the logger's username and avatar.
- **Order history:** browse every order ever made, newest first.
- **Robbery counter:** a shared tally with a +1 button, plus admin commands to correct it.
 
## Commands
 
| Command | What it does |
| --- | --- |
| `/order [customer]` | Start a new order. Pick items from the dropdowns, then press **Finish Order**. The `customer` field is optional. |
| `/open-orders` | Shows all the orders that haven't been completed yet. |
| `/order-history` | Shows all orders ever logged, with Prev/Next page buttons. |
| `/complete-order` | Marks an open order as completed (autocompletes from your open orders). |
| `/robbery-count` | Shows the robbery counter with a **Log a Robbery (+1)** button. Just a fun thingy |
| `/robbery-remove <amount>` | **Admin only.** Removes from the count. |
| `/robbery-set <amount>` | **Admin only.** Sets the count to an exact number. |
 
Admins for the robbery commands are anyone with the **Manage Server** or **Administrator** permission, plus any roles or users you add in the config (see below).
 
## Requirements
 
- Python 3.10 or newer
- A Discord bot token
 
## Setup
 
### 1. Create the bot on Discord
 
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
2. Open the **Bot** tab, click **Reset Token**, and copy the generated token. **DO NOT SHARE THIS TOKEN.**
3. Open **OAuth2 → URL Generator**.
   - Scopes: `bot` and `applications.commands`
   - Permissions: **Send Messages** and **Embed Links**
4. Open the generated URL and invite the bot to your server.
 
The bot doesn't need any privileged intents.
 
### 2. Install
 
<details>
<summary><b>macOS / Linux (Terminal, bash or zsh)</b></summary>
 
```bash
# Bash
git clone https://github.com/mecwl/Magnolia.git
cd Magnolia
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
echo "DISCORD_TOKEN=your-bot-token-here" > .env
python3 tomsdinermenu.py
```
 
- On Debian or Ubuntu, if `python3 -m venv` fails, run `sudo apt install python3-venv python3-pip` first.
- On macOS, if you don't have Python 3.10+, install it from [python.org](https://www.python.org/downloads/) or with `brew install python`.
 
</details>
 
<details>
<summary><b>Windows: Git Bash</b></summary>
 
```bash
# Bash
git clone https://github.com/mecwl/Magnolia.git
cd Magnolia
python -m venv venv
source venv/Scripts/activate
pip install -r requirements.txt
echo "DISCORD_TOKEN=your-bot-token-here" > .env
python tomsdinermenu.py
```
 
If `python` isn't recognised, use `py` instead (for example `py -m venv venv`).
 
</details>
 
<details>
<summary><b>Windows: PowerShell</b></summary>
 
```powershell
# PowerShell
git clone https://github.com/mecwl/Magnolia.git
cd Magnolia
py -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
Set-Content .env "DISCORD_TOKEN=your-bot-token-here"
py tomsdinermenu.py
```
 
- If activating fails with a "running scripts is disabled" error, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then try again.
- Use `Set-Content` to create `.env`, not `echo ... > .env`. In older PowerShell versions, `>` saves the file in an encoding the bot can't read.
 
</details>
 <details>
<summary><b> macOS / Linux: Fish</b></summary>
 
```fish
# Fish
git clone https://github.com/mecwl/Magnolia.git
cd Magnolia
python -m venv venv
source venv/Scripts/activate.fish
pip install -r requirements.txt
echo "DISCORD_TOKEN=your-bot-token-here" > .env
python tomsdinermenu.py
```
</details>

<details>
<summary><b>Windows: Command Prompt (cmd)</b></summary>
 
```bat
# Command Prompt
git clone https://github.com/mecwl/Magnolia.git
cd Magnolia
py -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
notepad .env
```
 
Notepad will ask to create the file. Click **Yes**, paste this in, save, and close it:
 
```
DISCORD_TOKEN=your-bot-token-here
```
 
Then start the bot:
 
```bat
py tomsdinermenu.py
```
 
</details>

You should see `Synced commands globally` and `Logged in as ...`. The bot is online for as long as the script is running. Stop it with `Ctrl + C`.
 
Commands are global, so they can take a few minutes to appear after the first launch. If they don't show up, restart your Discord app.
 
## Customization
 
Everything you're likely to change is at the top of `tomsdinermenu.py`.
 
- **Menu and prices:** edit the `MENU` dictionary. Each category becomes one dropdown, with a maximum of 25 items per category.
- **Robbery admins:** put role IDs in `ROBBERY_ADMIN_ROLE_IDS` and user IDs in `ROBBERY_ADMIN_USER_IDS`. Leave `[ID]` as it is to ignore a list.
- **Robbery button cooldown:** change `ROBBERY_BUTTON_COOLDOWN` (in seconds, `0` to disable).
- **Orders per page:** change `ITEMS_PER_PAGE`.
 
## Data
 
Orders and robbery counts are saved to `orders.json`, which is created automatically the first time something is logged. All servers share this one file, split up by server ID. It's excluded from Git, so your data stays in the folder running the bot.
 
To back up your data, copy `orders.json`. To start fresh, stop the bot and delete it.
 
## Troubleshooting
 
| Problem | Fix |
| --- | --- |
| "Set DISCORD_TOKEN in your .env file first" | `.env` is missing, misnamed (e.g. `.env.txt`), or not in the same folder you're running the script from. |
| `ModuleNotFoundError` | The virtual environment isn't active, or you skipped `pip install -r requirements.txt`. |
| `LoginFailure` / improper token | The token is wrong. Reset it in the Developer Portal and update `.env`. |
| Commands don't appear | Check the bot was invited with the `applications.commands` scope, wait a few minutes, and restart Discord. |
