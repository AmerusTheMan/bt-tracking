from flask import *
from flask import abort as fabort

import hashlib
import sqlite3
import re
from time import time
import app_secrets
import requests

def abort(status_code, message):
    response = make_response(f'{status_code}\n{message}')
    response.status_code = status_code
    fabort(response)


def make_app():
    app = Flask(__name__)
    app.config["db_path"] = "./sqlite.db"
    app.config["secret_key"] = app_secrets.secret_key
    app.config["mac_pattern"] = re.compile("^([0-9a-f]{2}[:]){5}([0-9a-f]{2})$")
    app.config["node_binary_path"] = "./binary.bin"

    db = sqlite3.connect(app.config["db_path"])
    db.execute("""
        CREATE TABLE IF NOT EXISTS "scans" (
            "node_mac"	    TEXT,
            "device_mac"    TEXT,
            "strength"	    INTEGER,
            "time"	        INT,
        
        CONSTRAINT fk_node_mac 
            FOREIGN KEY (node_mac)
            REFERENCES nodes(node_mac)
        );
    """)


    db.execute("""
        CREATE TABLE IF NOT EXISTS "nodes" (
            "id"        INT,
            "node_mac"  TEXT UNIQUE,
            "node_ip"   TEXT,
            "coord_x"   FLOAT,
            "coord_y"	FLOAT,
            "coord_z"	FLOAT,
            "room"      TEXT,
            "last_time_update" INT,
            PRIMARY KEY("node_mac")
        );
    """)

    db.commit()

    return app

app = make_app()




def dict_factory(cursor, row):
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(app.config["db_path"])
        g.db.row_factory = dict_factory
        g.db.execute("PRAGMA foreign_keys = ON")
    
    return g.db


def is_mac_addr(mac):
    return app.config["mac_pattern"].match(mac) 


def parse_scan_data():

    request_data = request.get_json()

    found_devices = request_data.get("found_devices", [])
    node_mac = request_data.get("node_mac", "")
    node_ip = str(request.remote_addr)
    secret_key = request_data.get("secret_key", "")

    if not type(found_devices) == list: abort(406, "type of found devices must be list")
    if not is_mac_addr(node_mac): abort(400, "node_mac does not match pattern")
    if not secret_key == app.config["secret_key"]: abort(401, "secret_key does not match")


    data = {
        "found_devices": found_devices,
        "node_mac": node_mac,
        "node_ip": node_ip,
        "secret_key": secret_key
    }

    return data


def get_local_binary_md5():
    try:
        node_binary = open(app.config["node_binary_path"], "rb").read()
    except FileNotFoundError as e:
        abort(404, "binary not found")
    return hashlib.md5(node_binary).hexdigest()
    


def node_health_check():
    db = get_db()
    down_nodes = db.execute("SELECT id, room, node_mac FROM nodes WHERE last_time_update<?", [int(time()-60*10)]).fetchall()
    print(down_nodes)
    if down_nodes:
        url = 'https://ntfy.sector18.net/bt-track'
        data = f"The following nodes have not updated time for 10 minutes: \n{[f"{node["id"]}, {node["node_mac"]}, {node["room"]}\n" for node in down_nodes]}"
        requests.post(url, data=data)




@app.route("/file.bin", methods=["GET"])
def send_binary():
    node_binary_md5 = request.headers.get("X-Esp32-Sketch-Md5", None)
    if not node_binary_md5: abort(400, "missing header 'x-esp32-sketch-md5'")
    
    
    local_binary_md5 = get_local_binary_md5()
    if node_binary_md5 == local_binary_md5: abort(304, "binary md5 is same")

    return send_file(app.config["node_binary_path"])


@app.route("/scans/new", methods=["POST"])
def new_scan():
    scan_data = parse_scan_data()

    db = get_db()

    try: 
        for device in scan_data["found_devices"]:
            assert is_mac_addr(device["device_mac"]), "device_mac does not match pattern"
            db.execute("""
                INSERT INTO scans
                (node_mac, device_mac, strength, time)
                VALUES
                (?, ?, ?, ?)    
            """, (scan_data["node_mac"].upper(), device["device_mac"], device["strength"], int(device["time"])))
    except sqlite3.IntegrityError as e:
        db.rollback()
        abort(406, "node_mac is not registered in database")
    except KeyError as e:
        db.rollback()
        abort(406, f"missing key in found device: {e}")
    except AssertionError as e:
        db.rollback()
        abort(406, e)

    db.execute("UPDATE nodes SET node_ip=? WHERE node_mac=?", (scan_data["node_ip"], scan_data["node_mac"].upper()))

    db.commit()
    

    return jsonify("204")


@app.route("/time", methods=["GET"])
def send_time():
    db = get_db()
    node_ip = request.remote_addr
    db.execute("UPDATE nodes SET last_time_update=? WHERE node_ip=?", (int(time()), node_ip))
    db.commit()
    node_health_check()
    return str(round(time()*1000, 1))



app.run("0.0.0.0", port=5000, debug=True)
