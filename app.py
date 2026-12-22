import os
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
database_url = os.environ.get("DATABASE_URL", "sqlite:///careerconnect.db")
if database_url.startswith("mysql://"):
    database_url = database_url.replace("mysql://", "mysql+pymysql://", 1)
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="seeker")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    jobs = db.relationship("Job", backref="recruiter", lazy=True)
    applications = db.relationship("Application", backref="applicant", lazy=True)

class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    company = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    job_type = db.Column(db.String(50), default="Full-time")
    salary = db.Column(db.String(80), default="Not disclosed")
    description = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    recruiter_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    applications = db.relationship("Application", backref="job", lazy=True, cascade="all, delete-orphan")

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    cover_note = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Applied")
    resume_filename = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)
    applicant_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("job_id", "applicant_id", name="unique_job_application"),)

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def role_required(role):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login"))
            if user.role != role and user.role != "admin":
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return decorator

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    location = request.args.get("location", "").strip()
    query = Job.query
    if q:
        query = query.filter(db.or_(Job.title.ilike(f"%{q}%"), Job.company.ilike(f"%{q}%"), Job.description.ilike(f"%{q}%")))
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
    jobs = query.order_by(Job.created_at.desc()).all()
    return render_template("index.html", jobs=jobs, q=q, location=location)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "seeker")
        if not name or not email or len(password) < 8 or role not in ("seeker", "recruiter"):
            flash("Enter valid details. Password must be at least 8 characters.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("This email is already registered.", "danger")
        else:
            user = User(name=name, email=email, password_hash=generate_password_hash(password), role=role)
            db.session.add(user); db.session.commit()
            session["user_id"] = user.id
            flash("Welcome to CareerConnect!", "success")
            return redirect(url_for("dashboard"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session.clear(); session["user_id"] = user.id
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    if user.role == "recruiter":
        jobs = Job.query.filter_by(recruiter_id=user.id).order_by(Job.created_at.desc()).all()
        return render_template("recruiter_dashboard.html", jobs=jobs)
    if user.role == "admin":
        return render_template("admin_dashboard.html", users=User.query.all(), jobs=Job.query.all(), applications=Application.query.all())
    applications = Application.query.filter_by(applicant_id=user.id).order_by(Application.created_at.desc()).all()
    return render_template("seeker_dashboard.html", applications=applications)

@app.route("/jobs/<int:job_id>")
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    already_applied = False
    user = current_user()
    if user and user.role == "seeker":
        already_applied = Application.query.filter_by(job_id=job.id, applicant_id=user.id).first() is not None
    return render_template("job_detail.html", job=job, already_applied=already_applied)

@app.route("/jobs/new", methods=["GET", "POST"])
@login_required
@role_required("recruiter")
def create_job():
    if request.method == "POST":
        job = Job(title=request.form["title"].strip(), company=request.form["company"].strip(),
                  location=request.form["location"].strip(), job_type=request.form["job_type"],
                  salary=request.form.get("salary", "").strip(), description=request.form["description"].strip(),
                  recruiter_id=current_user().id)
        if not all([job.title, job.company, job.location, job.description]):
            flash("Please fill all required fields.", "danger")
        else:
            db.session.add(job); db.session.commit()
            flash("Your job has been published.", "success")
            return redirect(url_for("dashboard"))
    return render_template("job_form.html", job=None)

@app.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@login_required
def edit_job(job_id):
    job = Job.query.get_or_404(job_id)
    if current_user().role != "admin" and job.recruiter_id != current_user().id:
        abort(403)
    if request.method == "POST":
        for field in ("title", "company", "location", "job_type", "salary", "description"):
            setattr(job, field, request.form.get(field, "").strip())
        db.session.commit(); flash("Job updated.", "success")
        return redirect(url_for("dashboard"))
    return render_template("job_form.html", job=job)

@app.route("/jobs/<int:job_id>/delete", methods=["POST"])
@login_required
def delete_job(job_id):
    job = Job.query.get_or_404(job_id)
    if current_user().role != "admin" and job.recruiter_id != current_user().id:
        abort(403)
    db.session.delete(job); db.session.commit()
    flash("Job deleted.", "info")
    return redirect(url_for("dashboard"))

@app.route("/jobs/<int:job_id>/apply", methods=["POST"])
@login_required
@role_required("seeker")
def apply_job(job_id):
    job = Job.query.get_or_404(job_id)
    if Application.query.filter_by(job_id=job.id, applicant_id=current_user().id).first():
        flash("You have already applied for this job.", "warning")
        return redirect(url_for("job_detail", job_id=job.id))
    filename = None
    uploaded = request.files.get("resume")
    if uploaded and uploaded.filename:
        safe = secure_filename(uploaded.filename)
        if not safe.lower().endswith((".pdf", ".doc", ".docx")):
            flash("Resume must be PDF, DOC or DOCX.", "danger")
            return redirect(url_for("job_detail", job_id=job.id))
        filename = f"{current_user().id}_{int(datetime.utcnow().timestamp())}_{safe}"
        uploaded.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    application = Application(job_id=job.id, applicant_id=current_user().id,
                              cover_note=request.form.get("cover_note", "").strip(), resume_filename=filename)
    db.session.add(application); db.session.commit()
    flash("Application submitted successfully.", "success")
    return redirect(url_for("dashboard"))

@app.route("/jobs/<int:job_id>/applicants")
@login_required
def applicants(job_id):
    job = Job.query.get_or_404(job_id)
    if current_user().role != "admin" and job.recruiter_id != current_user().id:
        abort(403)
    return render_template("applicants.html", job=job, applications=job.applications)

@app.route("/applications/<int:application_id>/status", methods=["POST"])
@login_required
def update_application(application_id):
    application = Application.query.get_or_404(application_id)
    if current_user().role != "admin" and application.job.recruiter_id != current_user().id:
        abort(403)
    status = request.form.get("status")
    if status in ("Applied", "Under Review", "Shortlisted", "Rejected"):
        application.status = status; db.session.commit()
        flash("Application status updated.", "success")
    return redirect(url_for("applicants", job_id=application.job_id))

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, message="You do not have permission to access this page."), 403

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The page you are looking for was not found."), 404

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
