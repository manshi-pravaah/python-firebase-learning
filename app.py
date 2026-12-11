
import os
import firebase_admin
from firebase_admin import firestore, auth
from google.auth.credentials import AnonymousCredentials
from dotenv import load_dotenv
from flask import Flask, request, jsonify, g
from functools import wraps

# ==========================================
# 1. LOAD ENVIRONMENT VARIABLES
# ==========================================

load_dotenv()

project_id = os.getenv("GCLOUD_PROJECT")

print("AUTH EMULATOR:", os.getenv("FIREBASE_AUTH_EMULATOR_HOST"))
print("FIRESTORE EMULATOR:", os.getenv("FIRESTORE_EMULATOR_HOST"))
print("PROJECT ID:", project_id)


# ==========================================
# 2. INITIALIZE FIREBASE
# ==========================================

if not project_id:
    raise ValueError("GCLOUD_PROJECT is missing from .env")

if not firebase_admin._apps:
    firebase_admin.initialize_app(
        credential=AnonymousCredentials(),
        options={"projectId": project_id}
    )

# Connect to Firestore
db = firestore.client()


# ==========================================
# 3. CREATE FLASK APPLICATION
# ==========================================

app = Flask(__name__)


# ==========================================
# 4. HOME / HEALTH CHECK API
# ==========================================

@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Python Flask API is running!"
    }), 200


# ==========================================
# 5. GET ALL STUDENTS
# ==========================================

@app.route("/students", methods=["GET"])
def get_students():

    students = db.collection("students").stream()

    result = []

    for student in students:
        data = student.to_dict()
        data["id"] = student.id
        result.append(data)

    return jsonify(result), 200


# ==========================================
# 6. CREATE A STUDENT
# ==========================================

@app.route("/students", methods=["POST"])
def create_student():

    data = request.get_json()

    if not data or "name" not in data:
        return jsonify({
            "error": "Student name is required"
        }), 400

    doc_ref = db.collection("students").document()

    student_data = {
        "name": data["name"],
        "course": data.get("course", ""),
        "year": data.get("year", 2027)
    }

    doc_ref.set(student_data)

    return jsonify({
        "message": "Student created successfully",
        "id": doc_ref.id,
        "student": student_data
    }), 201


# ==========================================
# 7. UPDATE A STUDENT
# ==========================================

@app.route("/students/<student_id>", methods=["PUT"])
def update_student(student_id):

    data = request.get_json()

    if not data:
        return jsonify({
            "error": "Update data is required"
        }), 400

    doc_ref = db.collection("students").document(student_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({
            "error": "Student not found"
        }), 404

    doc_ref.update(data)

    return jsonify({
        "message": "Student updated successfully",
        "id": student_id
    }), 200


# ==========================================
# 8. DELETE A STUDENT
# ==========================================

@app.route("/students/<student_id>", methods=["DELETE"])
def delete_student(student_id):

    doc_ref = db.collection("students").document(student_id)
    doc = doc_ref.get()

    if not doc.exists:
        return jsonify({
            "error": "Student not found"
        }), 404

    doc_ref.delete()

    return jsonify({
        "message": "Student deleted successfully"
    }), 200


# ==========================================
# 9. AUTHENTICATION DECORATOR
# ==========================================

def token_required(f):

    @wraps(f)
    def decorated(*args, **kwargs):

        # Read Authorization header
        auth_header = request.headers.get("Authorization")

        if not auth_header or not auth_header.startswith("Bearer "):
            return jsonify({
                "error": "Authentication token is missing"
            }), 401

        # Extract ID token
        id_token = auth_header[len("Bearer "):].strip()

        if not id_token:
            return jsonify({
                "error": "Authentication token is missing"
            }), 401

        try:
            # Verify token using Firebase Admin SDK
            decoded_token = auth.verify_id_token(id_token)

            # Store authenticated user information
            g.user = decoded_token

        except Exception as e:
            print("TOKEN ERROR:", repr(e))

            return jsonify({
                "error": "Invalid or expired authentication token"
            }), 401

        return f(*args, **kwargs)

    return decorated


# ==========================================
# 10. PROTECTED PROFILE API
# ==========================================

@app.route("/profile", methods=["GET"])
@token_required
def profile():

    return jsonify({
        "message": "Authentication successful!",
        "user_id": g.user["uid"],
        "email": g.user.get("email")
    }), 200


# ==========================================
# 11. RUN FLASK SERVER
# ==========================================

if __name__ == "__main__":
    app.run(debug=True, port=5000)
