# VPS deployment

URL: https://adelaly.com/color-palette-changer/

Gunicorn runs as `ubuntu`, the same account used to manage application files, listening only on
127.0.0.1:8001. systemd starts it at boot and restarts it after failure.
Debug and testing are disabled explicitly. Nginx proxies the full path to the
DispatcherMiddleware mount in deploy/wsgi.py. JavaScript API paths are relative
so the existing global /api/ continues serving the boardgames application.

Persistent palettes, uploads, outputs and drafts are stored in
/var/lib/color-palette-changer, managed by systemd StateDirectory. The working
directory is also /var/lib/color-palette-changer so relative
NumPy caches stay in persistent storage. The service
can write there and to its private temporary directory; its source is read-only.
The app has a shared public library without authentication, as in the original
application: visitors can upload, save and delete palettes.

Initial setup (Ubuntu, checkout at `/home/ubuntu/color-palette-changer`):

```sh
sudo apt-get install python3-venv nginx
python3 -m venv .venv
.venv/bin/python -m pip install -r deploy/requirements.lock
.venv/bin/python -m pytest -q
sudo install -m 644 deploy/color-palette-changer.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now color-palette-changer
```

The checkout and virtual environment must be readable/traversable by `ubuntu`.
Production data also belongs to `ubuntu:ubuntu`; manual file additions need no
account switching. Saved palettes (JSON and same-stem PNG) go in
`/var/lib/color-palette-changer/palettes/`; input images go in
`/var/lib/color-palette-changer/inputs/images/`.

For an existing deployment previously running as `palette`, stop the service,
run `sudo chown -R ubuntu:ubuntu /var/lib/color-palette-changer`, install the
updated unit, run `sudo systemctl daemon-reload`, and start the service.
Add these locations inside the existing HTTPS server block in
`/etc/nginx/sites-available/vps` (keep the other application's locations):

```nginx
location = /color-palette-changer {
    return 301 /color-palette-changer/;
}
location /color-palette-changer/ {
    client_max_body_size 16m;
    proxy_pass http://127.0.0.1:8001;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 180s;
}
```

Keep `proxy_pass` without a trailing slash to preserve the mount prefix.
Run `sudo nginx -t && sudo systemctl reload nginx`. Domain DNS and HTTPS
certificates must already be configured for `adelaly.com`.

Manage with:

    sudo systemctl status color-palette-changer
    sudo systemctl restart color-palette-changer
    sudo journalctl -u color-palette-changer -n 100 --no-pager

The installed unit is /etc/systemd/system/color-palette-changer.service.
Nginx configuration is /etc/nginx/sites-available/vps.
The source checkout contains local deployment changes; preserve them when
updating. Dependency versions installed for this deployment are recorded in
requirements.lock. After updating source/dependencies, run pytest and restart
the service. If changing the unit, install it and run systemctl daemon-reload.

