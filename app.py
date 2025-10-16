from flask import Flask, request, send_from_directory, jsonify
from flask_cors import CORS
from pymongo import MongoClient
from bson import ObjectId
from werkzeug.utils import secure_filename
import subprocess, os
import bcrypt
import base64

app = Flask(__name__, static_folder="static/hls")
CORS(app)

RTSP_URL = "rtsp://rtspstream:yMg7ZA0It_0XrPEQfHNAq@zephyr.rtsp.stream/traffic"
HLS_DIR = "static/hls"

# Ensure HLS directory exists
os.makedirs(HLS_DIR, exist_ok=True)
current_ffmpeg_process = None 


# Connect to MongoDB Atlas
MONGO_URI = "mongodb+srv://aakashspecs_db_user:mk6KTms5V5vjGO1y@stream.tbugk2n.mongodb.net/livestream?retryWrites=true&w=majority&appName=Stream"
client = MongoClient(MONGO_URI, tls=True,
      tlsAllowInvalidCertificates=True  # DISABLE certificate validation
 )
db = client.livestream
users_collection = db.users  
overlays = db.overlays
streams = db.streams


# Signup
@app.route("/api/signup", methods=["POST"])
def signup():
    try:
        data = request.json
        print(data)
        name = data.get("name")
        password = data.get("password")
        email = data.get("email")

        if not email or not password:
            return  "Name and password are required", 400
      
        if users_collection.find_one({"email": email}):
            return  "User already exists", 400

        # Hash password
        hashed_password = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

        # Insert user
        user = {"name": name, "password": hashed_password, "email": email}
        res = users_collection.insert_one(user)
        user["_id"] = str(res.inserted_id)
        del user["password"]  # Don't send password back

        return jsonify({"message": "User created successfully", "user": user}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Login
@app.route("/api/login", methods=["POST"])
def login():
    try:
        data = request.json
        email = data.get("email")
        password = data.get("password")

        if not email or not password:
            return jsonify({"error": "Name and password are required"}), 400

        user = users_collection.find_one({"email": email})
        if not user:
            return  "User not found", 404

        if bcrypt.checkpw(password.encode("utf-8"), user["password"]):
            # If Login successful
            user["_id"] = str(user["_id"])
            del user["password"]
            return jsonify({"message": "Login successful", "user": user}), 200
        else:
            return  "Invalid password", 401

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

# Creating Settings Data
@app.route("/api/overlays", methods=["POST"])
def create_overlay():
    try:
        # Text fields
        text = request.form.get("text")
        text_position_x = request.form.get("text_position_x")
        text_position_y = request.form.get("text_position_y")
        text_width = request.form.get("text_width")
        text_height = request.form.get("text_height")
        logo_position_x = request.form.get("logo_position_x")
        logo_position_y = request.form.get("logo_position_y")
        logo_width = request.form.get("logo_width")
        logo_height = request.form.get("logo_height")
        email = request.form.get("email")

        # Handle file upload
        logo_file = request.files.get("logo") 
        logo_base64 = None
        if logo_file:
            logo_base64 = base64.b64encode(logo_file.read()).decode("utf-8")


        # Prepare payload
        payload = {
            "text": text,
            "text_position_x": int(text_position_x) if text_position_x else 0,
            "text_position_y": int(text_position_y) if text_position_y else 0,
            "text_width": int(text_width) if text_width else 100,
            "text_height": int(text_height) if text_height else 50,
            "logo_position_x": int(logo_position_x) if logo_position_x else 0,
            "logo_position_y": int(logo_position_y) if logo_position_y else 0,
            "logo_width": int(logo_width) if logo_width else 100,
            "logo_height": int(logo_height) if logo_height else 50,
            "logo": logo_base64,
            "email" : email
        }

        res = overlays.insert_one(payload)
        payload["_id"] = str(res.inserted_id)

        print("Saved payload:", payload)
        return jsonify(payload), 201

    except Exception as e:
        print("Error inserting overlay:", e)
        return jsonify({"error": str(e)}), 500

# Send Settings Data
@app.route("/api/overlays", methods=["GET"])
def list_overlays():
    docs = list(overlays.find())
    for d in docs:
        d["_id"] = str(d["_id"])
    return jsonify(docs), 200

# Update Settings Data
@app.route("/api/overlays/<overlayId>", methods=["PUT"])
def update_overlay(overlayId):
    try:
        # Fetch existing overlay
        existing_overlay = overlays.find_one({"_id": ObjectId(overlayId)})
        if not existing_overlay:
            return jsonify({"error": "Overlay not found"}), 404

        # Handle form data
        text = request.form.get("text")
        text_position_x = request.form.get("text_position_x")
        text_position_y = request.form.get("text_position_y")
        text_width = request.form.get("text_width")
        text_height = request.form.get("text_height")
        logo_position_x = request.form.get("logo_position_x")
        logo_position_y = request.form.get("logo_position_y")
        logo_width = request.form.get("logo_width")
        logo_height = request.form.get("logo_height")
        email = request.form.get("email")

        # Handle file upload (optional)
        logo_file = request.files.get("logo")
        if logo_file:
            logo_base64 = base64.b64encode(logo_file.read()).decode("utf-8")
        else:
            logo_base64 = existing_overlay.get("logo")  # keep old logo

        # Prepare updated payload
        payload = {
            "text": text if text is not None else existing_overlay.get("text"),
            "text_position_x": int(text_position_x) if text_position_x else existing_overlay.get("text_position_x", 0),
            "text_position_y": int(text_position_y) if text_position_y else existing_overlay.get("text_position_y", 0),
            "text_width": int(text_width) if text_width else existing_overlay.get("text_width", 100),
            "text_height": int(text_height) if text_height else existing_overlay.get("text_height", 50),
            "logo_position_x": int(logo_position_x) if logo_position_x else existing_overlay.get("logo_position_x", 0),
            "logo_position_y": int(logo_position_y) if logo_position_y else existing_overlay.get("logo_position_y", 0),
            "logo_width": int(logo_width) if logo_width else existing_overlay.get("logo_width", 100),
            "logo_height": int(logo_height) if logo_height else existing_overlay.get("logo_height", 50),
            "logo": logo_base64,
            "email": email if email else existing_overlay.get("email")
        }

        # Update in MongoDB
        overlays.update_one({"_id": ObjectId(overlayId)}, {"$set": payload})
        print("Updated payload:", payload)
        # Fetch updated document
        updated_doc = overlays.find_one({"_id": ObjectId(overlayId)})
        updated_doc["_id"] = str(updated_doc["_id"])

        print("Updated overlay:", updated_doc)
        return jsonify(updated_doc), 200

    except Exception as e:
        print("Error updating overlay:", e)
        return jsonify({"error": str(e)}), 500


# Delete Settings Data
@app.route("/api/overlays/<overlayId>", methods=["DELETE"])
def delete_overlay(overlayId):
    overlays.delete_one({"_id": ObjectId(overlayId)})
    return jsonify({"deleted": overlayId})





def stop_ffmpeg():
    global current_ffmpeg_process
    if current_ffmpeg_process and current_ffmpeg_process.poll() is None:
        current_ffmpeg_process.terminate()
        current_ffmpeg_process.wait(timeout=5)
        current_ffmpeg_process = None

@app.route("/start_stream", methods=["GET"])
def start_stream():
    global current_ffmpeg_process
    stop_ffmpeg()

    cmd = [
        "ffmpeg",
        "-rtsp_transport", "tcp",
        "-i", RTSP_URL,
        "-c:v", "copy",
        "-f", "hls",
        "-hls_time", "2",
        "-hls_list_size", "3",
        "-hls_flags", "delete_segments",
        f"{HLS_DIR}/index.m3u8"
    ]
    current_ffmpeg_process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return jsonify({"message": "Stream started"}), 200

@app.route("/api/start_stream", methods=["POST"])
def start_stream_dynamic():
    global current_ffmpeg_process

    try:
        data = request.json
        rtsp_url = data.get("rtsp_url")
        if not rtsp_url:
            return jsonify({"error": "RTSP URL is required"}), 400

        # Kill existing ffmpeg process
        stop_ffmpeg()

        cmd = [
            "ffmpeg",
            "-rtsp_transport", "tcp",
            "-i", rtsp_url,
            "-c:v", "copy",
            "-f", "hls",
            "-hls_time", "2",
            "-hls_list_size", "3",
            "-hls_flags", "delete_segments",
            f"{HLS_DIR}/index.m3u8"
        ]

        current_ffmpeg_process = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return jsonify({"message": "Stream started successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/hls/<path:filename>")
def hls_files(filename):
    return send_from_directory(HLS_DIR, filename)

@app.route("/status")
def status():
    return jsonify({"status": "running"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
