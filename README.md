# WormDisco - Discord turn alerts for *Dune: Imperium*

This is a Python script that monitors asynchronous online games of
[Dire Wolf Digital's adaptation of the card game *Dune: Imperium*](https://www.direwolfdigital.com/dune-imperium/)
and sends a notification to one or more [Discord](https://discord.com) channels whenever a new turn
starts and the active player changes. This saves players from having to continuously log in to the
server to check if they have a new turn to play.

## Etymology

- *Worm*: legacy/internal name of the *Dune: Imperium* digital game server and client, based
on reverse-engineered resource names.
- *Disco*: abbreviation of *Discord*.

## Connection methods

Information about active games is retrieved by logging in to Dire Wolf's game server via a human
player's account in the same way that the Steam Windows client does so. A player's username and
password must therefore be provided. All games visible to that user are subject to monitoring.
More specifically, an undocumented and unsupported HTTP API exposed by the game server is called;
hence, this could stop working at any time if Dire Wolf decide to change the API.

Notification messages are sent to Discord channels via Webhooks.
See [this article](https://support.discord.com/hc/en-us/articles/228383668-Intro-to-Webhooks) for a
user-friendly introduction to Webhooks in Discord, and
[this article](https://docs.discord.com/developers/resources/webhook#execute-webhook)
for technical details.

## Prerequisites

- [Python](https://www.python.org/) 3
  (tested with Python 3.15.3 but probably works with other versions).

- The optional [sqlite3](https://docs.python.org/3/library/sqlite3.html) module for Python
  (should be present in most distributions).

- The third-party [HTTPX](https://www.python-httpx.org/) package for Python.

## Installation and usage

Clone this repository with Git, or download the repository contents from
[GitHub](https://github.com/joodicator/WormDisco). Copy `wormdisco_config.py.template`
to `wormdisco_config.py` and edit to configure according to your needs.

Start the program by running `wormdisco.py` with the Python 3 interpreter, for example
on the Linux command line in the directory containing `wormdisco.py`:
```sh
python3 -y wormdisco.py
```

On startup, the program creates an SQLite database file at `wormdisco.db` in
the working directory, where persistent state such as the last status of all
known games is saved. To reset the state, delete this file and restart the
program.

The program runs indefinitely once started, but for convenience and reliability you
will probably want to configure it to start automatically on system startup, and
restart in case it crashes due to errors. On Linux systems that use SystemD, this
can be done with a unit file similar to the following (this is a user unit file;
adjust as necessary if you want a system unit):
```systemd
# /home/jc/.config/systemd/user/wormdisco.service

[Unit]
Description=wormdisco

[Install]
WantedBy=default.target

[Service]
WorkingDirectory=/home/jc/local/wormdisco
ExecStart=/usr/bin/env python3 -u wormdisco.py
Restart=on-failure
RestartSec=10
```

## Possible future extensions

This is a work in progress, and might be updated in the future with:
- better error messages on configuration errors
- automatic detection of Dire Wolf/Discord account mapping via linked Steam accounts;
- support for platforms other than Discord;
- support for games visible to multiple different Dire Wolf users;
- support for running without using a human Dire Wolf user account;
- inclusion of more in-game information in the notifications;
- customisation of the notifications' format and contents;
- more comprehensive documentation, tests, and packaging/release infrastructure.

## Contributing

Suggested improvements are welcome, both via issues on the GitHub repository
and via pull requests.
