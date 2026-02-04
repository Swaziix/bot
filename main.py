import discord
from discord.ext import commands
import os
import time
import re

# =======================
# 🔧 CONFIG
# =======================

TOKEN = os.getenv("TOKEN")
if not TOKEN:
    raise ValueError("⚠️ TOKEN manquant")

ROLE_ID = 1466908303308357644       # Rôle pour statut .gg/oqtf
GUILD_ID = 1450503984778317918
TARGET_TEXT = ".gg/oqtf"

LINK_ALLOWED_ROLE = 1450609607025364992  # Rôle autorisé à poster des liens
LOG_CHANNEL_ID = 1466896972475531447     # Salon pour logs

intents = discord.Intents.default()
intents.members = True
intents.presences = True
intents.messages = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# =======================
# 🔗 ANTI-LINK STRICT
# =======================

LINK_REGEX = re.compile(
    r"(https?://\S+|discord\.gg/\S+|\.?gg/\S*|\bgg\b)", 
    re.IGNORECASE
)

# =======================
# ⏱️ ANTI-SPAM
# =======================

SPAM_DELAY = 4
SPAM_LIMIT = 5
user_messages = {}
user_lock = {}  # user_id : unlock_timestamp

# =======================
# 🤖 ANTI-BOT
# =======================

AUTHORIZED_BOTS = []  # ajoute des IDs si besoin

# =======================
# 🔒 COMMANDES RESTRICT
# =======================

AUTHORIZED_USERS = [
    141033874716229632,1393825400936988672,221368117442510850,  # TON ID Discord
]

def is_authorized():
    async def predicate(ctx):
        return ctx.author.id in AUTHORIZED_USERS
    return commands.check(predicate)

# =======================
# 📤 LOG FUNCTION
# =======================

async def log_message(content):
    channel = bot.get_channel(LOG_CHANNEL_ID)
    if channel:
        await channel.send(content)

# =======================
# 🤖 EVENTS
# =======================

@bot.event
async def on_ready():
    print(f"Connecté en tant que {bot.user}")
    await log_message(f"✅ Bot connecté : {bot.user}")

@bot.event
async def on_presence_update(before, after):
    if not after.guild or after.guild.id != GUILD_ID:
        return

    role = after.guild.get_role(ROLE_ID)
    if not role:
        return

    custom_status = None
    for activity in after.activities:
        if isinstance(activity, discord.CustomActivity):
            custom_status = activity.name

    has_text = custom_status and TARGET_TEXT in custom_status
    has_role = role in after.roles

    try:
        if has_text and not has_role:
            await after.add_roles(role, reason="Statut détecté")
            print(f"➕ Rôle ajouté à {after}")
            await log_message(f"➕ Rôle ajouté à {after} pour statut `{TARGET_TEXT}`")

        elif not has_text and has_role:
            await after.remove_roles(role, reason="Statut retiré")
            print(f"➖ Rôle retiré à {after}")
            await log_message(f"➖ Rôle retiré à {after} pour statut retiré")

    except discord.Forbidden:
        print("❌ Permissions insuffisantes")
        await log_message(f"❌ Permissions insuffisantes pour {after}")

# =======================
# 📩 MESSAGES (anti-link + anti-spam)
# =======================

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    if message.guild.id != GUILD_ID:
        return

    user_id = message.author.id
    now = time.time()

    # 🔐 Lock utilisateur pour spam
    if user_id in user_lock:
        if now < user_lock[user_id]:
            try:
                await message.delete()
                print(f"🛑 Message supprimé (lock) : {message.author}")
                await log_message(f"🛑 Message supprimé (lock) : {message.author} | `{message.content}`")
            except:
                pass
            return
        else:
            del user_lock[user_id]

    # 🔗 Anti-link STRICT sauf rôle autorisé
    allowed_roles = [role.id for role in message.author.roles]
    if LINK_REGEX.search(message.content) and LINK_ALLOWED_ROLE not in allowed_roles:
        try:
            await message.delete()
            print(f"🔗 Lien supprimé : {message.author}")
            await log_message(f"🔗 Lien supprimé : {message.author} | `{message.content}`")
        except:
            pass
        return

    # ⏱️ Anti-spam
    if user_id not in user_messages:
        user_messages[user_id] = []

    user_messages[user_id].append(now)
    user_messages[user_id] = [t for t in user_messages[user_id] if now - t <= SPAM_DELAY]

    if len(user_messages[user_id]) >= SPAM_LIMIT:
        try:
            await message.author.timeout(
                discord.utils.utcnow() + discord.timedelta(minutes=1),
                reason="Spam détecté"
            )
            print(f"⏱️ Spam sanctionné (lock 1 min) : {message.author}")
            await log_message(f"⏱️ Spam sanctionné (lock 1 min) : {message.author}")
        except:
            pass

        user_lock[user_id] = now + 60
        user_messages[user_id].clear()
        return

    await bot.process_commands(message)

# =======================
# 🤖 ANTI-BOT JOIN
# =======================

@bot.event
async def on_member_join(member):
    if member.guild.id != GUILD_ID:
        return

    if member.bot and member.id not in AUTHORIZED_BOTS:
        try:
            await member.ban(reason="Bot non autorisé")
            print(f"🤖 Bot banni : {member}")
            await log_message(f"🤖 Bot banni : {member}")
        except:
            print("❌ Impossible de bannir le bot")
            await log_message(f"❌ Impossible de bannir le bot : {member}")

# =======================
# 🛠️ COMMANDES ADMIN
# =======================

@bot.command()
@is_authorized()
async def clear(ctx, amount: int):
    if amount <= 0 or amount > 100:
        return
    await ctx.channel.purge(limit=amount + 1)
    await ctx.send(f"✅ {amount} messages supprimés", delete_after=5)
    await log_message(f"🧹 {ctx.author} a supprimé {amount} messages dans #{ctx.channel}")

@bot.command()
@is_authorized()
async def ban(ctx, member: discord.Member, *, reason="Aucune raison"):
    try:
        await member.ban(reason=reason)
        await ctx.send(f"✅ {member} a été banni ({reason})", delete_after=5)
        await log_message(f"🔨 {ctx.author} a banni {member} ({reason})")
    except:
        await ctx.send("❌ Impossible de bannir ce membre", delete_after=5)
        await log_message(f"❌ {ctx.author} n'a pas pu bannir {member}")

@bot.command()
@is_authorized()
async def to(ctx, member: discord.Member, minutes: int, *, reason="Aucune raison"):
    try:
        duration = discord.utils.utcnow() + discord.timedelta(minutes=minutes)
        await member.timeout(duration, reason=reason)
        await ctx.send(f"✅ {member} en timeout pour {minutes} min ({reason})", delete_after=5)
        await log_message(f"⏱️ {ctx.author} a mis {member} en timeout {minutes} min ({reason})")
    except:
        await ctx.send("❌ Impossible de mettre ce membre en timeout", delete_after=5)
        await log_message(f"❌ {ctx.author} n'a pas pu mettre {member} en timeout")

# =======================
# 🚀 LANCEMENT
# =======================

bot.run(TOKEN)
