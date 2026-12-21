#!/usr/bin/env python3

from itertools import *
from collections import *
import time
import json
import sys
import httpx
import urllib.parse
import sqlite3
import random

from wormdisco_config import *

POLL_INTERVAL_S = 10
DB_FILENAME = 'wormdisco.db'

WORM_HEADERS = {
    'User-Agent': 'UnityPlayer/6000.3.17f1 (UnityWebRequest/1.0, libcurl/8.10.1-DEV)',
    'X-Client-Platform': 'WindowsPlayer',
    'X-Client-Version': '4.2.2.1875',
    'X-Client': 'worm',
    'X-Unity-Version': '6000.3.17f1',
    'Accept': '*/*',
    'Accept-Encoding': 'deflate, gzip',
}

WORM_AUTH_HOST = 'ak57vzqnbk.execute-api.us-west-2.amazonaws.com'
WORM_AUTH_PATH = '/prod/account/v2/userpassauth'

WORM_GAMES_HOST = 'zqfztpavme.execute-api.us-west-2.amazonaws.com'
WORM_GAMES_PATH = '/ProdWorm/game/v1/getgames?client=worm'

worm_http_client = httpx.Client(headers=WORM_HEADERS, http2=True)
discord_http_client = httpx.Client()

def main():
    init_db()
    auth_token = None

    while True:

        if auth_token is None:
            auth_token = get_auth_token()

        try:
            games = get_games(auth_token)
        except httpx.HTTPStatusError as err:
            if err.status not in (401, 403): raise
            print(err, file=sys.stderr)
            auth_token = None
            games = None

        if games is not None:
            for game in games:
                handle_game_update(game)

        clean_db()
        time.sleep(POLL_INTERVAL_S)

def db_connect():
    conn = sqlite3.connect(DB_FILENAME)
    conn.autocommit = False
    conn.row_factory = DbRow
    return conn

def init_db():
    with db_connect() as conn:
        config_table_exists = conn.execute("""
            SELECT * FROM [sqlite_schema] WHERE
                [type] = 'table' AND
                [name] = 'config'
        """).fetchone() is not None

        if not config_table_exists:
            conn.executescript("""
                CREATE TABLE [config] (
                    [schema_version] INT NOT NULL DEFAULT 0
                ) STRICT;

                INSERT INTO [config] DEFAULT VALUES;
            """);

        schema_version, = conn.execute("SELECT [schema_version] FROM [config]").fetchone()

        if schema_version <= 0:
            conn.executescript("""
                CREATE TABLE [games] (
                    [game_id] TEXT NOT NULL PRIMARY KEY,
                    [created_time] INT NOT NULL,
                    [last_move_time] INT NOT NULL,
                    [last_turn_number] INT NOT NULL,
                    [last_active_player_id] TEXT NOT NULL
                ) STRICT, WITHOUT ROWID;

                UPDATE [config] SET [schema_version] = 1;
            """)

        if schema_version <= 1:
            conn.executescript("""
                ALTER TABLE [games] ADD [last_seen_time] INT;
                UPDATE [games] SET [last_seen_time] = [last_move_time];

                UPDATE [config] SET [schema_version] = 2;
            """)

        if schema_version <= 2:
            hexits = '0123456789abcdef'
            new_device_id = str.join('', (random.choice(hexits) for i in range(40)))
            conn.execute("ALTER TABLE [config] ADD [device_id] TEXT")
            conn.execute("UPDATE [config] SET [device_id] = ?", (new_device_id,))
            conn.execute("UPDATE [config] SET [schema_version] = 3")

        conn.commit()

def handle_game_update(game):
    assert isinstance(game, dict)

    options = game['options']
    assert isinstance(options, dict)

    is_live = options['LiveGame']
    if isinstance(is_live, str): is_live = json.loads(is_live.lower())
    assert isinstance(is_live, bool)
    if is_live: return # Only handle asynchronous games

    game_id = game['gameID']
    assert isinstance(game_id, str)

    game_name = game['gameName']
    assert isinstance(game_name, str)

    created_time = game['createdAt']
    assert isinstance(created_time, int)

    last_move_time = game['lastMove']
    assert isinstance(last_move_time, int)

    turn_number = game['turnNumber']
    assert isinstance(turn_number, int)

    active_player_id = game['activePlayer']
    assert isinstance(active_player_id, str)

    players = game['names']
    assert isinstance(players, list)

    for player in players:
        assert isinstance(player, dict)

        player_id = player['accountID']
        assert isinstance(player_id, str)

        if player_id == active_player_id: break
    else:
        assert False, 'No player exists with accountID equal to activePlayer.'
    
    active_player_name = player['username']
    assert isinstance(active_player_name, str)

    with db_connect() as conn:
        turn_handled = conn.execute("""
            SELECT * FROM [games] WHERE
                [game_id] = ? AND
                [last_turn_number] = ? AND
                [last_active_player_id] = ?
        """, (game_id, turn_number, active_player_id)).fetchone() is not None

    if not turn_handled:
        print(time.strftime('=== %Y-%m-%d %H:%M:%S ==='), file=sys.stderr)
        print(json.dumps(game, indent='  '), file=sys.stderr)
        
        discord_user_id = DIREWOLF_TO_DISCORD_USERS.get(active_player_name)
        active_player_text = (
            active_player_name if discord_user_id is None else
            f'<@{discord_user_id}> ({active_player_name})')
        message = f'{game_name}, turn {turn_number}: **{active_player_text}** to play.'
        execute_webhook(message)

        print(message)
        print(file=sys.stderr)

    with db_connect() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO [games] (
                [game_id],
                [created_time],
                [last_move_time],
                [last_turn_number],
                [last_active_player_id],
                [last_seen_time]
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (game_id, created_time, last_move_time, turn_number, active_player_id, int(time.time())))
        conn.commit()

def clean_db():
    with db_connect() as conn:
        conn.execute("""
            DELETE FROM [games] WHERE
                [last_seen_time] < unixepoch() - 604800
        """)
        conn.commit()

def get_games(auth_token):
    res = worm_http_client.get(
        url=urllib.parse.urlunsplit(('https', WORM_GAMES_HOST, WORM_GAMES_PATH, '', '')),
        headers={'dwd_platform_token': auth_token},
    )
    return res.json()

def get_auth_token():
    with db_connect() as conn:
        device_id, = conn.execute("SELECT [device_id] FROM [config]").fetchone()

    res = worm_http_client.post(
        url=urllib.parse.urlunsplit(('https', WORM_AUTH_HOST, WORM_AUTH_PATH, '', '')),
        data={
            'username': DIREWOLF_EMAIL,
            'password': DIREWOLF_PASSWORD,
            'format': 'json',
            'deviceID': device_id,
        },
    )
    return res.text

def execute_webhook(message):
    for url in DISCORD_WEBHOOK_URLS:
        discord_http_client.post(
            url=url + '?' + urllib.parse.urlencode({'wait': True}),
            data={'content': message},
        )

class DbRow(sqlite3.Row):
    def __repr__(self):
        return f'{{{', '.join(f'{repr(k)}: {repr(v)}' for k, v in zip(self.keys(), self))}}}'

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
