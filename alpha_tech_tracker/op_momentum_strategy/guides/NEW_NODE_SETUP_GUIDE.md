# Setting up a trading node

How to set up a server that runs the engines from cron. There are two cases, and they share most steps:

- **Move:** a running node gets replaced. Everything is copied from it (step 3A).
- **Fresh:** there is no node to copy from. The code comes from git, the settings from the private backup (step 3B).

A move takes one evening. The best one is before a weekend or a market holiday: the 03:30 starts on closed days then run for real,
without trading, before the first session. "What has been tested" at the end says which steps have run for real.

**This repo is public.** Keep addresses, keys, account numbers, capital and live flags out of this file. They are on the node and in its
private backup (step 8).

## Rules

1. **Only one node may have the crontab and the live engines.** Two live engines on the same account send every order twice.
2. Switch only when the market is closed and all accounts are flat.
3. Until the switch, the new node runs tests and mock engines only.
4. Keys go from machine to machine with `scp` or into a hidden prompt, never through git, a chat or a screenshot.

## What a node runs

All times in this guide are New York time.

| Job | Starts | Folder in `/home/ec2-user` |
|---|---|---|
| Bar broadcaster: one TradeStation stream, shared by the engines through a local socket | 03:30 daily, `trade_engines.sh` | `alpha_tech_tracker_stock_engine` |
| Win-rate engine and stock engine | 03:30 daily, `trade_engines.sh` | `alpha_tech_tracker`, `alpha_tech_tracker_stock_engine` |
| Wave setup monitor (alerts) | 00:00 Mon-Fri | `alpha_tech_tracker` |
| Wave engine | 04:00 Mon-Fri | `alpha_tech_tracker` |
| High-growth patterns (HGTP) engine, checks, report | from 04:05 Mon-Fri, `hgtp_mock.sh` | `alpha_tech_tracker_hgtp` |

`trade_engines.sh restart` pulls the code first and then starts the broadcaster and both engines, so the 04:00 jobs must come after it.
If a pull fails, it stops there and **no live engine starts**.

## Fill in first

In one terminal on your own computer, and keep it open:

```bash
KEY=~/.ssh/trade-node.pem        # private SSH key that opens both servers
NEW=ec2-user@203.0.113.10        # the new node
OLD=ec2-user@203.0.113.20        # the running node (move only)
BACKUP=~/trade_node_backup       # private folder, outside every git repo
```

## Step 1: create the server

| Setting | Choose | Why |
|---|---|---|
| System | Amazon Linux 2023, x86_64, OS only | The login name must be `ec2-user`: the scripts use `/home/ec2-user/...` |
| Region | Ohio (us-east-2) | A broker request takes 16-20 ms from there, about 60 ms from Oregon (measured 12-2026) |
| Memory | 4 GB, or 2 GB with swap | All jobs need about 1.8 GB (estimate). With 1 GB and no swap a node once stopped answering |
| Disk | 30 GB or more | A node used 13 GB after ten months |
| Address | Static (Lightsail: static IP, EC2: Elastic IP) | Otherwise it changes at every stop and start |
| Firewall | Only SSH (port 22), from your own address. For a move also from the old node | Nothing else has to be reachable. Lightsail opens port 80 by default: delete that rule |
| Backups | Automatic daily snapshots | |

If the server was created with another SSH key, add the public half of `$KEY` to `~/.ssh/authorized_keys` on it.

**Check:** `ssh -i $KEY $NEW 'grep PRETTY /etc/os-release; uname -m; free -m; df -h /'`

## Step 2: base system (on the new node)

```bash
sudo dnf -y upgrade --releasever=latest
sudo dnf -y install cronie at rsync git sysstat tk        # Amazon Linux 2023 comes without cron
sudo systemctl enable --now crond atd sysstat
sudo dd if=/dev/zero of=/swapfile bs=1M count=2048
sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile swap swap defaults 0 0' | sudo tee -a /etc/fstab
sudo git config --system url."https://github.com/".insteadOf "git@github.com:"
```

The last line makes every `git pull` use https, so a public repo needs no key on the node. **Before the repo is made private,** give the
node its own read-only deploy key, or the next 03:30 pull fails:

```bash
ssh-keygen -t ed25519 -N '' -C trade-node -f ~/.ssh/id_ed25519
cat ~/.ssh/id_ed25519.pub                                 # GitHub: repo > Settings > Deploy keys, without write access
ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts   # compare it with the fingerprints GitHub publishes
sudo git config --system --unset url."https://github.com/".insteadOf
```

## Step 3A: move: copy from the running node

On your computer. The list says what stays behind: SSH keys, caches, old key files, and process-ID files, which could make a `stop`
command end an unrelated program. Add whatever else the old node no longer needs (`ssh -i $KEY $OLD 'du -sh ~/* | sort -rh | head -20'`).

```bash
cat > copy_exclude.txt <<'X'
/.ssh/
/.cache/
/.config/
/.docker/
/.bash_history
/.python_history
/.viminfo
/.env.docker
/alpha_tech_tracker*/setup.sh
.local_env
config.json.bak*
*.pid
__pycache__/
X
scp -i $KEY copy_exclude.txt $OLD:

copy() {     # copy "-a --stats" copies; with n (-ain) it only lists what it would do
  ssh-agent bash -c "ssh-add -q $KEY && ssh -A -i $KEY $OLD 'rsync $1 -e \"ssh -o StrictHostKeyChecking=accept-new\" --exclude-from=copy_exclude.txt ~/ $NEW:'"
}
copy "-a --stats"
```

The files go straight from the old node to the new one, and no key stays on either. The temporary agent holds only `$KEY`. Don't forward
your normal SSH agent, because it may hold other keys.

Right after every copy, on the new node:

```bash
mv ~/trade_engines.sh ~/trade_engines.sh.NOT_YET                         # nobody starts a live engine by accident
sed -i '/alpha_tech_tracker\/setup\.sh/d; /\.local_env/d' ~/.bashrc      # keys in the environment would override config.json
```

## Step 3B: fresh: install Python, code and settings

On the new node:

```bash
sudo dnf -y install gcc make patch zlib-devel bzip2 bzip2-devel readline-devel sqlite sqlite-devel openssl-devel tk-devel \
  libffi-devel xz-devel
git clone https://github.com/pyenv/pyenv.git ~/.pyenv
git clone https://github.com/pyenv/pyenv-virtualenv.git ~/.pyenv/plugins/pyenv-virtualenv
~/.pyenv/bin/pyenv install 3.8.18
~/.pyenv/bin/pyenv virtualenv 3.8.18 alpha_tech_tracker                  # .python-version in the repo expects this name

R=https://github.com/victor-huang/alpha_tech_tracker.git; B=open_market_momentum_stategy
git clone -b $B $R ~/alpha_tech_tracker
git clone -b $B $R ~/alpha_tech_tracker_stock_engine
git clone -b hgtp-additions $R ~/alpha_tech_tracker_hgtp                 # $B once that branch is merged
mkdir -p ~/alpha_tech_tracker_hgtp/market_data/cache                     # not needed once that branch has the fix of 2026-12-25
~/.pyenv/versions/alpha_tech_tracker/bin/python -m pip install -r ~/alpha_tech_tracker/requirements.txt
```

Then put the settings back from the private backup, on your computer:

```bash
scp -i $KEY $BACKUP/node_YYYY-MM-DD.tgz $NEW:node.tgz
ssh -i $KEY $NEW 'tar xzf node.tgz && rm node.tgz && mv trade_engines.sh trade_engines.sh.NOT_YET'
```

## Step 4: settings

Each of the three folders has its own `alpha_tech_tracker/op_momentum_strategy/config.json` (not in git):

| Section | For |
|---|---|
| `alpaca` | Live Alpaca key: the stock engine's orders, and price history for all engines |
| `alpaca_paper` | Paper key: the wave engine |
| `tradestation_credentials`, `tradestation` | TradeStation app, account and environment (`sim` or `live`) |
| `tradestation_session` | Login tokens. The engines renew and save them |
| `telegram`, `clicksend` | Alerts |

- **Environment variables win over `config.json`.** On a node no `~/.bashrc` or other startup file may set `ALPACA_*` or `TS_*`.
- The HGTP engine also needs `logs/hgtp_engine_config.json` in its folder; see "Set up" in its guide.
- **TradeStation login:** a moved or restored node keeps its login. If `--verify` says it has expired, log in again. The server has no
  browser, so your computer's is used through a tunnel:

```bash
ssh -i $KEY -L 8080:localhost:8080 $NEW                   # on your computer; the next lines run on the node
cd ~/alpha_tech_tracker && export PYTHONPATH=$PWD         # then the same in the stock engine's folder
A="$HOME/.pyenv/versions/alpha_tech_tracker/bin/python -m alpha_tech_tracker.op_momentum_strategy.tradestation_auth"
$A --verify || $A                                         # open the address it prints in your browser
```

## Step 5: tests that cannot trade (on the new node)

```bash
P=~/.pyenv/versions/alpha_tech_tracker/bin/python; OP=alpha_tech_tracker.op_momentum_strategy
cd ~/alpha_tech_tracker && export PYTHONPATH=$PWD

# 1. Python and its system libraries: "ok", then nothing
$P -c "import ssl, sqlite3, numpy, pandas, alpaca, $OP.trade_engine; print('ok', ssl.OPENSSL_VERSION)"
find ~/.pyenv/versions/3.8.18/lib/python3.8/lib-dynload -name '*.so' | xargs ldd | grep 'not found'

# 2. git and Python the way cron sees them: three times "3.8.18"
for r in alpha_tech_tracker alpha_tech_tracker_stock_engine alpha_tech_tracker_hgtp; do
  env -i HOME=$HOME PATH=$HOME/.pyenv/shims:$HOME/.pyenv/bin:/usr/local/bin:/usr/bin:/bin \
    bash -c "cd ~/$r && git fetch --dry-run && echo $r && python -c 'import sys, alpaca; print(sys.version.split()[0])'"
done

# 3. unit tests: nothing failed
$P -m pip install -q pytest-mock==3.14.1      # a virtualenv copied from an older node may lack it
$P -m pytest tests/op_momentum_trade_engine tests/trade_api -q

# 4. a past day with mock fills: the same trades as on your computer or the old node
$P -m $OP.op_momentum_trade_engine run --replay-date 2026-12-18 --mock-trade-execution --no-notify --trade-type stock \
  --tickers AMD COIN META NVDA PLTR TSLA --selector win-rate --window M1 09:30 3 --window A1 10:30 3 --top 3 --capital 10000 \
  --feed sip --score-feed sip 2>&1 | grep -A9 'DAILY TRADE SUMMARY'

# 5. both brokers answer (reads only): the same P&L as on the old node
C=alpha_tech_tracker/op_momentum_strategy/config.json
$P -m $OP.fetch_broker_pnl --broker tradestation --config ~/alpha_tech_tracker/$C --start 2026-12-21 --end 2026-12-24
$P -m $OP.fetch_broker_pnl --broker alpaca --config ~/alpha_tech_tracker_stock_engine/$C --start 2026-12-21 --end 2026-12-24

# 6. one Telegram message arrives
$P -c "from $OP import config as c; c._load_config(); c._send_telegram('Test message from the new node')"

# 7. cron runs at the right New York minute (only while the node has no crontab)
crontab -l 2>/dev/null | grep -q . || {
  { echo 'CRON_TZ=America/New_York'; TZ=America/New_York date -d '+90 sec' '+%M %H * * * date > ~/cron_test.txt'; } | crontab -
  sleep 100; cat ~/cron_test.txt; crontab -r; rm ~/cron_test.txt; }
```

8\. `sudo reboot`, then: the address is the same, and `systemctl is-active crond; swapon --show` shows cron and swap.

Test replays write to the engine's normal log file, `logs/op_momentum_<today>.log` (UTC date). Delete that file before the switch, or your
tests end up in the log of a real day.

**If the next session is a trading day,** also run a mock engine next to the old node for one session before the switch: start the
broadcaster (`$P -m $OP.bar_broadcaster start --tickers ...`, from the stock engine's folder) and an engine with
`--mock-trade-execution --market-data-source local_ts_broadcast --no-notify`. Look for HTTP 429 in the logs of both nodes: TradeStation
counts requests per user, so both nodes share one allowance.

## Step 6: the switch

Market closed, all accounts flat, nobody else working on the old node.

**Move:**

1. Old node: remove the schedule first, then stop everything.

   ```bash
   mkdir -p ~/setup_backups && crontab -l > ~/setup_backups/crontab_cutover && crontab -r
   ~/trade_engines.sh stop; ~/hgtp_mock.sh stop
   cd ~/alpha_tech_tracker && export PYTHONPATH=$PWD; P=~/.pyenv/versions/alpha_tech_tracker/bin/python
   $P -m alpha_tech_tracker.op_momentum_strategy.wave_setup_monitor stop
   $P -m alpha_tech_tracker.op_momentum_strategy.op_momentum_trade_engine stop --strategy wave-setups
   ps -eo args | grep -c '[a]lpha_tech_tracker.op_momentum'     # must print 0
   ```

2. Your computer: the last copy. `--delete` removes files on the new node that the old one no longer has, such as old git branch files
   that would break the next pull. Read the list of the first line before you run the second. The third compares every file by checksum
   (about a minute) and must list nothing.

   ```bash
   copy "-ainO --delete --exclude=/.pyenv/" | grep deleting
   copy "-aOc --delete --exclude=/.pyenv/ --stats"
   copy "-ainOc --delete --exclude=/.pyenv/"
   ```

   Keep the `c`. Without it rsync only looks at size and time, and it once missed a `config.json` that both nodes had saved in the same
   second.

3. Old node: `mv ~/trade_engines.sh ~/trade_engines.sh.OFF`
4. New node:

   ```bash
   rm -f ~/trade_engines.sh.NOT_YET
   sed -i '/alpha_tech_tracker\/setup\.sh/d; /\.local_env/d' ~/.bashrc
   crontab ~/setup_backups/crontab_cutover && crontab -l | diff - ~/setup_backups/crontab_cutover && echo same
   ```

**Fresh:** `mv ~/trade_engines.sh.NOT_YET ~/trade_engines.sh && crontab ~/setup_backups/crontab_current`

Then take a snapshot of the new node.

## Step 7: the first starts and the first session

| When | Check |
|---|---|
| A closed day, 03:40 | `~/trade_engines_cron.log`: both pulls worked. The engine logs say the market is closed |
| First session, 04:10 | `~/trade_engines.sh status`: everything runs. No errors in the logs. Each engine's log shows the right account (live, paper, simulator) |
| 08:30 | **Go or no-go:** data streams connected, no HTTP 401 or 429, more than 300 MB of memory free (`free -m`) |
| 09:25 | Last moment to go back to the old node |
| 09:46 | First signals and orders |
| 16:45 | The P&L in the logs equals the brokers' (`fetch_broker_pnl`) |

**Going back before 09:25:** on the new node, save and remove the crontab and stop everything (step 6.1). On the old node:

```bash
mv ~/trade_engines.sh.OFF ~/trade_engines.sh && crontab ~/setup_backups/crontab_cutover
env -i HOME=$HOME PATH=$HOME/.pyenv/shims:$HOME/.pyenv/bin:/usr/local/bin:/usr/bin:/bin ~/trade_engines.sh start
```

Then run the crontab's other start lines by hand, because their times have passed.

**If the node fails with a position open:** don't start the engine on the other node, because it doesn't know that position. Close it on
the broker's website, keep both nodes off for the day, and go back in the evening.

## Step 8: afterwards

1. **Private backup,** after the switch and after every change of the crontab, a start script or a setting. It holds keys, so keep it in a
   private folder outside git. A fresh node is built from it.

   ```bash
   (umask 077; mkdir -p $BACKUP; ssh -i $KEY $NEW 'mkdir -p setup_backups && crontab -l > setup_backups/crontab_current
     tar cz --ignore-failed-read trade_engines.sh hgtp_mock.sh setup_backups/crontab_current \
       alpha_tech_tracker*/alpha_tech_tracker/op_momentum_strategy/{config,accounts}.json \
       alpha_tech_tracker*/logs/*_{state,config}.json 2>/dev/null' > $BACKUP/node_$(date +%F).tgz)
   tar tzf $BACKUP/node_$(date +%F).tgz
   ```

2. **Address in one place:** give the node a name in `~/.ssh/config` on your computer (`Host trade-node`, with `HostName`, `User` and
   `IdentityFile`) and use that name in scripts, in `.claude/commands/` and in notes.
3. **Old node:** stop it after the first clean day. Without its crontab, starting it later starts no engine. After about 10 clean sessions
   take a last snapshot and delete it, remove its SSH key from GitHub, and take its address out of the new node's firewall.

## Problems and fixes

| Problem | Cause and fix |
|---|---|
| No live engine after 03:30 | A `git pull` failed; see `~/trade_engines_cron.log`. Local changes in a checkout, or the repo became private (step 2) |
| `FileNotFoundError: .../market_data/cache` | Fresh node with code from before 2026-12-25: create that folder (step 3B) |
| Unit tests: `fixture 'mocker' not found` | The virtualenv is older than 2026-12-25: `pip install pytest-mock==3.14.1` |
| An engine uses the wrong Alpaca account or gets HTTP 401 | A key in the environment overrides `config.json`: check `~/.bashrc` and `env` |
| TradeStation answers HTTP 401 | The login has expired (step 4) |
| TradeStation answers HTTP 429 | Too many streams or requests for one user, for example two nodes at once. Stop the one that isn't live |
| "No market data" for one ticker | It is missing in the broadcaster's `--tickers` |
| The node stops answering SSH | Out of memory. Add swap or a bigger server |
| `python` is 3.9 in a cron job | The crontab's `PATH` line is missing, or the virtualenv has another name than `alpha_tech_tracker` |
| Scheduled jobs start at the wrong hour | Each `CRON_TZ=` line in the crontab counts for the lines below it |

## What has been tested

- **Move, 2026-12-24, EC2 (2 GB) to Lightsail (2 GB, Amazon Linux 2023):** steps 1 to 6 for real, in about 25 minutes with all tests. 4 GB
  took two minutes to copy. Replays of three days with 19 tickers took nine minutes on the new server.
- **Fresh, 2026-12-24, in a clean Amazon Linux 2023 container:** step 3B, all unit tests, and a replay with the same trades as on a
  working computer. Settings were put back from a backup with dummy files.
- **Not tested yet:** the deploy key (step 2), a complete TradeStation login through the tunnel (the tunnel itself works), and step 7.

## Checklist for one node

Copy it into a private note.

```text
Node: ____  Date: ____  Replaces: ____
[ ] 1 server: system, memory, disk, static address, firewall, snapshots
[ ] 2 base system, swap, git access
[ ] 3 copy or fresh install; start script renamed to .NOT_YET; no keys in ~/.bashrc
[ ] 4 settings; TradeStation login valid
[ ] 5 tests 1 to 8
[ ] 6 accounts flat; old crontab removed; last copy lists nothing; new crontab installed
[ ] 7 first start on a closed day; first session: 04:10, 08:30, 09:46, 16:45
[ ] 8 backup; address in ~/.ssh/config; old node stopped, later deleted
```
