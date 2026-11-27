import mimetypes
import os
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from forms import LoginForm, ProfileForm, RegisterForm
from models import Student, User, db

app = Flask(__name__, instance_relative_config=True)

app.config["SECRET_KEY"] = "my-secret-key"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(
    app.instance_path, "app.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
ALLOWED_MIMETYPES = {"image/jpeg", "image/png"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(os.path.join(app.root_path, UPLOAD_FOLDER), exist_ok=True)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


def allowed_image_file(file_storage):
    filename = file_storage.filename or ""
    if "." not in filename:
        return False, "File must have an extension."
    ext = filename.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return False, "Invalid file type. Only .jpg, .jpeg, and .png are allowed."

    guessed_mime, _ = mimetypes.guess_type(filename)
    mimetype = file_storage.mimetype or guessed_mime
    if mimetype not in ALLOWED_MIMETYPES:
        return False, "Invalid MIME type for image upload."

    return True, ""


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact")
def contact():
    return render_template("contact.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        email_clean = form.email.data.strip()
        existing_user = User.query.filter_by(email=email_clean).first()
        if existing_user:
            flash("Email already registered.")
            return redirect(url_for("register"))

        hashed_pw = generate_password_hash(form.password.data)
        user = User(
            email=email_clean,
            password=hashed_pw,
            role=form.role.data,
        )
        db.session.add(user)
        db.session.commit()
        flash(f"Registration successful as {user.role}!")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash("Logged in successfully.")
            return redirect(url_for("students"))
        flash("Invalid email or password.")
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("home"))


@app.route("/students")
@login_required
def students():
    student_list = Student.query.order_by(Student.full_name).all()
    return render_template("students.html", students=student_list)


@app.route("/add-student", methods=["POST"])
@login_required
def add_student():
    if current_user.role != "admin":
        flash("Access denied: Only admin users can add students.")
        return redirect(url_for("students"))

    name = request.form["name"].strip()
    email = request.form["email"].strip()
    if not name or not email:
        flash("Full name and email are required.")
        return redirect(url_for("students"))

    student = Student(full_name=name, email=email)
    db.session.add(student)
    db.session.commit()
    flash("Student added successfully.")
    return redirect(url_for("students"))


@app.route("/delete-student/<int:id>")
@login_required
def delete_student(id):
    if current_user.role != "admin":
        flash("Access denied: Only admin users can delete students.")
        return redirect(url_for("students"))

    student = db.session.get(Student, id)
    if not student:
        flash("Student not found.")
        return redirect(url_for("students"))

    db.session.delete(student)
    db.session.commit()
    flash("Student deleted successfully.")
    return redirect(url_for("students"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = db.session.get(User, current_user.id)
    form = ProfileForm(obj=user)

    if form.validate_on_submit():
        user.display_name = (
            form.display_name.data.strip() if form.display_name.data else None
        )

        uploaded_file = form.profile_pic.data
        if uploaded_file and uploaded_file.filename:
            is_valid, error_msg = allowed_image_file(uploaded_file)
            if not is_valid:
                flash(error_msg)
                return redirect(url_for("profile"))

            safe_name = secure_filename(uploaded_file.filename)
            stored_filename = f"user_{user.id}_{safe_name}"
            save_path = os.path.join(
                app.root_path, app.config["UPLOAD_FOLDER"], stored_filename
            )
            uploaded_file.save(save_path)
            user.image_filename = stored_filename

        db.session.commit()
        flash("Profile updated successfully.")
        return redirect(url_for("profile"))

    return render_template("profile.html", form=form, user=user)


if __name__ == "__main__":
    os.makedirs(app.instance_path, exist_ok=True)
    with app.app_context():
        db.create_all()
    app.run(debug=True)