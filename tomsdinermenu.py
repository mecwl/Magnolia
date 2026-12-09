import asyncio
import json
import os
import shutil
import time
import hashlib
import aiohttp
from datetime import datetime, timezone
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

# =====================================================================
#  non-env config
# =====================================================================

BOT_TOKEN = os.getenv("DISCORD_TOKEN", "[BOT_TOKEN]")   
DATA_FILE = Path("orders.json")                         # order storage
MAX_ITEMS_PER_ORDER = 40
ITEMS_PER_PAGE = 5                                      # orders shown per page in open-orders / order-history

# ---- robbery counter ----
ROBBERY_ADMIN_ROLE_IDS = ["[ID]"]   # <-- role IDs allowed to remove/set the count
ROBBERY_ADMIN_USER_IDS = ["[ID]"]   
ROBBERY_BUTTON_COOLDOWN = 30        # seconds 

# ---- profile/customization ----
PROFILE = {
    "username": "magnolia",            # <-- bot's account name 
    "nickname": "|[ Magnolia ]|",        # <-- name shown in each server 
    "description": "Your own shark-girl waitress! Creates, logs, and shows you all existing orders. Find more at https://github.com/mecwl/Magnolia ",      # <-- 400 characters max
    "avatar_file": "botpfp.png",         # <-- picture has to be in the project folder
}
PROFILE_STATE_FILE = Path("profile_state.json")
    
# =====================================================================
#  menu (prices in dollars)
# =====================================================================

MENU = {
    "🍳 Breakfast": [
        ("Pancakes, Bacon", 3.30),
        ("Waffles, Bacon", 3.50),
        ("Egg, Bacon, Toast", 3.00),
        ("+ Bacon (add-on)", 1.70),
        ("+ Hashbrowns (add-on)", 1.20),
    ],
    "🍔 Sandwiches & Mains": [
        ("Ham and Cheese", 2.20),
        ("Grilled Cheese", 1.40),
        ("BLT", 2.40),
        ("Burger", 2.00),
        ("Cheeseburger", 2.20),
        ("T-Bone Steak", 7.00),
        ("Ribeye Steak", 7.00),
        ("Pork Chops and Eggs", 5.10),
        ("Grilled Chicken", 4.90),
    ],
    "🥤 Drinks": [
        ("Soda", 1.10),
        ("Coffee", 1.10),
        ("Hot Chocolate", 1.10),
        ("Orange Juice", 1.10),
        ("Milk", 1.10),
    ],
    "⭐ Community Menu": [
        ("Water", 0.00),
        ("Water (greedy price)", 0.50),
        ("Tea", 1.10),
        ("Milkshake", 1.50),
        ("Soup", 4.50),
        ("Fries", 1.40),
        ("Special Fries", 200.00),
        ("Mac n' Cheese", 5.00),
        ("Choc Chip Waffles", 3.00),
        ("Choc Chip Pancakes", 3.00),
        # Sauces had no price listed - change the 0.00 if you charge for them
        ("+ Sauce: Chocolate (add-on)", 0.00),
        ("+ Sauce: Strawberry (add-on)", 0.00),
        ("+ Sauce: Blueberry (add-on)", 0.00),
    ],
}

# =====================================================================
#  data storage meow (might figure out a permanent solution for this someday..
# =====================================================================

data_lock = asyncio.Lock()


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def _blank_guild() -> dict:
    return {"next_id": 1, "orders": [], "robberies": 0}


def _read_file() -> dict:
    if not DATA_FILE.exists():
        return {"guilds": {}}
    with DATA_FILE.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    if "guilds" in raw:
        return raw

def _read_file() -> dict:
    if not DATA_FILE.exists():
        return {"guilds": {}}
    with DATA_FILE.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    if "guilds" in raw:
        return raw

    # old format file that we lowkirkuenly do not need
    return {"guilds": {}}


def _write_file(data: dict) -> None:
    tmp = DATA_FILE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    tmp.replace(DATA_FILE)


def load_guild(guild_id: int) -> dict:
    guild_data = _read_file()["guilds"].get(str(guild_id), _blank_guild())
    guild_data.setdefault("next_id", 1)
    guild_data.setdefault("orders", [])
    guild_data.setdefault("robberies", 0)
    return guild_data


def save_guild(guild_id: int, guild_data: dict) -> None:
    data = _read_file()
    data["guilds"][str(guild_id)] = guild_data
    _write_file(data)


# =====================================================================
#   embeds
# =====================================================================

def group_items(items: list[dict]) -> list[str]:
    """Turn a list of items into lines like '2x Burger - $4.00'."""
    counts: dict[tuple, int] = {}
    for it in items:
        key = (it["name"], it["price"])
        counts[key] = counts.get(key, 0) + 1
    return [
        f"**{qty}x** {name} — {money(price * qty)}"
        for (name, price), qty in counts.items()
    ]


def order_embed(order: dict) -> discord.Embed:
    completed = order["status"] == "completed"
    title = f"Order #{order['id']}"
    if order.get("customer"):
        title += f" — for {order['customer']}"
    embed = discord.Embed(
        title=title,
        description="\n".join(group_items(order["items"])) or "*No items*",
        color=discord.Color.green() if completed else discord.Color.orange(),
        timestamp=datetime.fromisoformat(order["created_at"]),
    )
    embed.set_author(name=order["user_name"], icon_url=order["user_avatar"])
    embed.add_field(name="Total", value=money(order["total"]), inline=True)
    embed.add_field(
        name="Status",
        value="🟢 Completed" if completed else "🟠 Open",
        inline=True,
    )
    embed.set_footer(text="Tom's Diner • logged")
    return embed


# ====================================================================
#  /order
# ====================================================================

class ItemSelect(discord.ui.Select):
    def __init__(self, category: str, items: list[tuple[str, float]], row: int):
        self.items_list = [(name, round(price * 100)) for name, price in items]
        options = [
            discord.SelectOption(
                label=name,
                value=str(i),
                description="Free" if cents == 0 else money(cents),
            )
            for i, (name, cents) in enumerate(self.items_list)
        ]
        super().__init__(placeholder=category, options=options, min_values=1, max_values=1, row=row)

    async def callback(self, interaction: discord.Interaction):
        view: "OrderView" = self.view  # type: ignore
        if len(view.items) >= MAX_ITEMS_PER_ORDER:
            await interaction.response.send_message(
                f"That's the max of {MAX_ITEMS_PER_ORDER} items per order!", ephemeral=True
            )
            return
        name, cents = self.items_list[int(self.values[0])]
        view.items.append({"name": name, "price": cents}) 
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class OrderView(discord.ui.View):
    def __init__(self, owner: discord.abc.User, guild_id: int, customer: str | None):
        super().__init__(timeout=900)  # 15 minutes
        self.owner = owner
        self.guild_id = guild_id
        self.customer = customer
        self.items: list[dict] = []
        self.message: discord.Message | None = None

        for row, (category, items) in enumerate(MENU.items()):
            self.add_item(ItemSelect(category, items, row))

    def build_embed(self) -> discord.Embed:
        total = sum(i["price"] for i in self.items)
        title = "📝 New Order"
        if self.customer:
            title += f" — for {self.customer}"
        embed = discord.Embed(
            title=title,
            description="\n".join(group_items(self.items))
            if self.items
            else "*Nothing yet — pick items from the dropdowns below.*",
            color=discord.Color.blurple(),
        )
        embed.set_author(name=self.owner.name, icon_url=self.owner.display_avatar.url)
        embed.add_field(name="Running Total", value=money(total))
        embed.set_footer(text="Pick items, then press Finish Order")
        return embed

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner.id:
            await interaction.response.send_message(
                "This isn't your order — run `/order` to start your own.", ephemeral=True
            )
            return False
        return True

    async def on_timeout(self):
        if self.message:
            for child in self.children:
                child.disabled = True  # type: ignore
            try:
                await self.message.edit(content="⌛ Order timed out (not saved).", view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="Finish Order", style=discord.ButtonStyle.success, emoji="✅", row=4)
    async def finish(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.items:
            await interaction.response.send_message("Add at least one item first!", ephemeral=True)
            return

        async with data_lock:
            guild_data = load_guild(self.guild_id)
            order = {
                "id": guild_data["next_id"],
                "user_id": self.owner.id,
                "user_name": self.owner.name,
                "user_avatar": self.owner.display_avatar.url,
                "customer": self.customer,
                "items": self.items,
                "total": sum(i["price"] for i in self.items),
                "status": "open",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "completed_at": None,
            }
            guild_data["next_id"] += 1
            guild_data["orders"].append(order)
            save_guild(self.guild_id, guild_data)

        self.stop()
        await interaction.response.edit_message(
            content=f"✅ Order **#{order['id']}** logged!", embed=order_embed(order), view=None
        )

    @discord.ui.button(label="Undo Last", style=discord.ButtonStyle.secondary, emoji="↩️", row=4)
    async def undo(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.items:
            self.items.pop()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger, emoji="✖️", row=4)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content="❌ Order cancelled.", embed=None, view=None)


# ====================================================================
#  /open-orders and /order-history
# ====================================================================

class PagedOrders(discord.ui.View):
    def __init__(self, owner_id: int, header: str, orders: list[dict]):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.header = header
        self.pages = [orders[i : i + ITEMS_PER_PAGE] for i in range(0, len(orders), ITEMS_PER_PAGE)]
        self.page = 0
        self.total_orders = len(orders)
        self.message: discord.Message | None = None
        self._sync_buttons()

    def _sync_buttons(self):
        self.prev_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= len(self.pages) - 1

    def content(self) -> str:
        return f"**{self.header}** — {self.total_orders} total • page {self.page + 1}/{len(self.pages)}"

    def embeds(self) -> list[discord.Embed]:
        return [order_embed(o) for o in self.pages[self.page]]

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("Run the command yourself to flip pages.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        if self.message:
            for child in self.children:
                child.disabled = True  # type: ignore
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    @discord.ui.button(label="Prev", style=discord.ButtonStyle.secondary, emoji="◀️")
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        self._sync_buttons()
        await interaction.response.edit_message(content=self.content(), embeds=self.embeds(), view=self)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.secondary, emoji="▶️")
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        self._sync_buttons()
        await interaction.response.edit_message(content=self.content(), embeds=self.embeds(), view=self)


async def send_paged(interaction: discord.Interaction, header: str, orders: list[dict]):
    view = PagedOrders(interaction.user.id, header, orders)
    if len(view.pages) <= 1:
        await interaction.response.send_message(content=view.content(), embeds=view.embeds())
    else:
        await interaction.response.send_message(content=view.content(), embeds=view.embeds(), view=view)
        view.message = await interaction.original_response()


# =====================================================================
#  robbery counter
# =====================================================================
_robbery_last_press: dict[tuple[int, int], float] = {}


def _ids(values) -> set[int]:
    return {int(v) for v in values if str(v).isdigit()}


def is_robbery_admin(interaction: discord.Interaction) -> bool:
    user = interaction.user
    if not isinstance(user, discord.Member):
        return False
    perms = user.guild_permissions
    if perms.administrator or perms.manage_guild:
        return True
    if user.id in _ids(ROBBERY_ADMIN_USER_IDS):
        return True
    allowed_roles = _ids(ROBBERY_ADMIN_ROLE_IDS)
    return any(role.id in allowed_roles for role in user.roles)


async def change_robberies(guild_id: int, delta: int | None = None, set_to: int | None = None) -> int:
    async with data_lock:
        guild_data = load_guild(guild_id)
        current = guild_data["robberies"]
        new = set_to if set_to is not None else current + (delta or 0)
        new = max(0, new)
        guild_data["robberies"] = new
        save_guild(guild_id, guild_data)
    return new


def robbery_embed(count: int, note: str | None = None) -> discord.Embed:
    if count == 0:
        text = "Tom's Diner hasn't been robbed yet. Lucky!"
    elif count == 1:
        text = "Tom's Diner has been robbed **1 time** so far."
    else:
        text = f"Tom's Diner has been robbed **{count} times** so far."

    embed = discord.Embed(
        title="🚨 Robbery Counter",
        description=f"# {count}\n{text}",
        color=discord.Color.red(),
    )
    if note:
        embed.set_footer(text=note)
    return embed


class RobberyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)  # persistent

    @discord.ui.button(
        label="Log a Robbery (+1)",
        style=discord.ButtonStyle.danger,
        emoji="🚨",
        custom_id="robbery:add",
    )
    async def add_robbery(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.guild_id is None:
            await interaction.response.send_message("This only works in a server.", ephemeral=True)
            return

        key = (interaction.guild_id, interaction.user.id)
        now = time.monotonic()
        last = _robbery_last_press.get(key, 0)
        if now - last < ROBBERY_BUTTON_COOLDOWN:
            wait = int(ROBBERY_BUTTON_COOLDOWN - (now - last)) + 1
            await interaction.response.send_message(
                f"Slow down! You can log another robbery in {wait}s.", ephemeral=True
            )
            return
        _robbery_last_press[key] = now

        count = await change_robberies(interaction.guild_id, delta=1)
        await interaction.response.edit_message(
            embed=robbery_embed(count, f"Last logged by {interaction.user.display_name}"),
            view=self,
        )

class DinerBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.default())
        self._profile_applied = False

    async def setup_hook(self):
        self.add_view(RobberyView())
        await self.tree.sync()
        print("Synced commands globally")

    async def on_ready(self):
        print(f"Logged in as {self.user} (ID: {self.user.id})")
        if not self._profile_applied:
            self._profile_applied = True
            await self.apply_profile()
        for guild in self.guilds:
            await self.apply_nickname(guild)

    async def on_guild_join(self, guild: discord.Guild):
        await self.apply_nickname(guild)

    @staticmethod
    def _is_set(value: str | None) -> bool:
        return bool(value) and not value.startswith("[")

    async def apply_nickname(self, guild: discord.Guild):
        nick = PROFILE["nickname"]
        if not self._is_set(nick) or guild.me is None or guild.me.nick == nick:
            return
        try:
            await guild.me.edit(nick=nick)
        except discord.HTTPException:
            print(f"Couldn't set nickname in {guild.name} (needs the Change Nickname permission)")

    async def apply_profile(self):
        avatar_path = Path(PROFILE["avatar_file"])
        avatar_bytes = avatar_path.read_bytes() if avatar_path.exists() else None

        fingerprint = hashlib.sha256(
            json.dumps(
                {"u": PROFILE["username"], "d": PROFILE["description"]}, sort_keys=True
            ).encode()
            + (avatar_bytes or b"")
        ).hexdigest()
        if PROFILE_STATE_FILE.exists():
            saved = json.loads(PROFILE_STATE_FILE.read_text(encoding="utf-8"))
            if saved.get("fingerprint") == fingerprint:
                return

        try:
            changes = {}
            if self._is_set(PROFILE["username"]) and PROFILE["username"] != self.user.name:
                changes["username"] = PROFILE["username"]
            if avatar_bytes:
                changes["avatar"] = avatar_bytes
            if changes:
                await self.user.edit(**changes)

            if self._is_set(PROFILE["description"]):
                async with aiohttp.ClientSession() as session:
                    async with session.patch(
                        "https://discord.com/api/v10/applications/@me",
                        headers={"Authorization": f"Bot {BOT_TOKEN}"},
                        json={"description": PROFILE["description"][:400]},
                    ) as resp:
                        if resp.status >= 300:
                            print(f"Couldn't set description: {resp.status} {await resp.text()}")

            PROFILE_STATE_FILE.write_text(json.dumps({"fingerprint": fingerprint}), encoding="utf-8")
            print("Bot profile updated")
        except discord.HTTPException as e:
            print(f"Couldn't update bot profile: {e}")


bot = DinerBot()


@bot.tree.command(name="order", description="Start logging a new order at Tom's Diner")
@app_commands.guild_only()
@app_commands.describe(customer="Optional: who the order is for")
async def order_cmd(interaction: discord.Interaction, customer: str | None = None):
    view = OrderView(interaction.user, interaction.guild_id, customer)
    await interaction.response.send_message(embed=view.build_embed(), view=view)
    view.message = await interaction.original_response()


@bot.tree.command(name="open-orders", description="Show all orders that haven't been completed yet")
@app_commands.guild_only()
async def open_orders(interaction: discord.Interaction):
    guild_data = load_guild(interaction.guild_id)
    orders = [o for o in guild_data["orders"] if o["status"] == "open"]  # oldest first
    if not orders:
        await interaction.response.send_message("🎉 No open orders right now!")
        return
    await send_paged(interaction, "Open Orders", orders)


@bot.tree.command(name="order-history", description="Show every order that has ever been logged")
@app_commands.guild_only()
async def order_history(interaction: discord.Interaction):
    guild_data = load_guild(interaction.guild_id)
    orders = list(reversed(guild_data["orders"]))  # newest first
    if not orders:
        await interaction.response.send_message("No orders have been logged yet.")
        return
    await send_paged(interaction, "Order History", orders)


@bot.tree.command(name="complete-order", description="Mark an open order as completed")
@app_commands.guild_only()
@app_commands.describe(order_id="The order to complete")
async def complete_order(interaction: discord.Interaction, order_id: int):
    async with data_lock:
        guild_data = load_guild(interaction.guild_id)
        order = next((o for o in guild_data["orders"] if o["id"] == order_id), None)
        if order is None:
            await interaction.response.send_message(f"Couldn't find order #{order_id}.", ephemeral=True)
            return
        if order["status"] == "completed":
            await interaction.response.send_message(f"Order #{order_id} is already completed.", ephemeral=True)
            return
        order["status"] = "completed"
        order["completed_at"] = datetime.now(timezone.utc).isoformat()
        save_guild(interaction.guild_id, guild_data)
    await interaction.response.send_message(f"✅ Order **#{order_id}** completed!", embed=order_embed(order))


@complete_order.autocomplete("order_id")
async def complete_order_autocomplete(interaction: discord.Interaction, current: str):
    if interaction.guild_id is None:
        return []
    open_orders_list = [o for o in load_guild(interaction.guild_id)["orders"] if o["status"] == "open"]
    return [
        app_commands.Choice(
            name=f"#{o['id']} — {o['user_name']} — {money(o['total'])}", value=o["id"]
        )
        for o in open_orders_list
        if current in str(o["id"])
    ][:25]


@bot.tree.command(name="robbery-count", description="See how many times the diner has been robbed")
@app_commands.guild_only()
async def robbery_count(interaction: discord.Interaction):
    count = load_guild(interaction.guild_id)["robberies"]
    await interaction.response.send_message(embed=robbery_embed(count), view=RobberyView())


@bot.tree.command(name="robbery-remove", description="(Admin) Remove robberies from the counter")
@app_commands.guild_only()
@app_commands.describe(amount="How many robberies to remove")
async def robbery_remove(interaction: discord.Interaction, amount: app_commands.Range[int, 1, 1000]):
    if not is_robbery_admin(interaction):
        await interaction.response.send_message("You don't have permission to do that.", ephemeral=True)
        return
    count = await change_robberies(interaction.guild_id, delta=-amount)
    await interaction.response.send_message(
        f"🛠️ {interaction.user.mention} removed **{amount}** from the robbery count. It's now **{count}**."
    )


@bot.tree.command(name="robbery-set", description="(Admin) Set the robbery counter to an exact number")
@app_commands.guild_only()
@app_commands.describe(amount="The new total")
async def robbery_set(interaction: discord.Interaction, amount: app_commands.Range[int, 0, 100000]):
    if not is_robbery_admin(interaction):
        await interaction.response.send_message("You don't have permission to do that.", ephemeral=True)
        return
    count = await change_robberies(interaction.guild_id, set_to=amount)
    await interaction.response.send_message(
        f"🛠️ {interaction.user.mention} set the robbery count to **{count}**."
    )


if __name__ == "__main__":
    if BOT_TOKEN == "[BOT_TOKEN]" or not BOT_TOKEN:
        raise SystemExit("Set DISCORD_TOKEN in your .env file first (see .env.example).")
    bot.run(BOT_TOKEN)
