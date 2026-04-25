# Django Price Tracker

Track competitor product price

---

## Features

- Django project preconfigured with:
  - Custom user model
  - Role-based access (SuperUser / Admin / Standard)
  - Page-level permission system
  - Audit logging
  - Timestamped models
- Environment-based configuration using `.env`
- PostgreSQL support
- TailwindCSS (local build — no CDN)
- Permission-aware UI rendering
- Clean structure for client-specific apps

---

## Tech Stack

- **Backend:** Django
- **Database:** PostgreSQL
- **Frontend:** Django Templates + TailwindCSS
- **Auth:** Custom user roles & permissions
- **Styling:** TailwindCSS (compiled locally)

---

## Python Environment Setup

### 1. Verify installation
```bash
docker --version
docker compose version
```

### 2. Project Structure
```cpp
price_tracker/
├── docker/
│   └── django/
│       ├── Dockerfile
│       └── entrypoint.sh
src/
├── manage.py
├── project/
├── accounts/          # existing auth/users app
├── audit/             # existing audit logging app
├── common/            # shared utilities, base models, mixins
├── tracking/
├── scraping/
├── dashboard/
├── templates/
├── static/
├── .env
├── .gitignore
├── docker-compose.yml
├── requirements.txt
└── README.md
```

### 3. Configure `.env`

Create a .env file and add:

```yaml
DEBUG=1
DJANGO_SECRET_KEY=dev-secret-key
ALLOWED_HOSTS=localhost,127.0.0.1

DJANGO_SUPERUSER_USERNAME=admin
DJANGO_SUPERUSER_EMAIL=admin@example.com
DJANGO_SUPERUSER_PASSWORD=admin123

POSTGRES_DB=your_db_name
POSTGRES_USER=your_db_user
POSTGRES_PASSWORD=your_db_password
POSTGRES_HOST=localhost
POSTGRES_PORT=5432 # MySQL default 3306, postgres 5432
```

---

## Running the App (First Time)

### 4. Build Docker images (Just one Time)
```bash
docker compose build
```

### 5. Start containers
```bash
docker compose up
```

This will automatically:
 - Start PostgreSQL
 - Run database migrations
 - Create a Django superuser (if not exists)
 - Start Django development server

### 6. Access the App
Open App with http://localhost:8000

Use credential given in .env file

### 7. Stopping the App (recommended daily use)
```bash
docker compose stop
```

### 8. Starting the App (recommended daily use)
```bash
docker compose start
```

### 9. Restarting After Changes
After changing Python deps, Dockerfile, or compose file

```bash
docker compose down
docker compose up --build
```

### 10. Updated models by make migrations and migrate
```bash
docker compose exec web python manage.py makemigrations

docker compose exec web python manage.py migrate
```
---

## 🧹 Resetting the Database (DANGEROUS)
⚠️ This deletes all data.

```bash
docker compose down -v
docker compose up --build
```

Use only if:
 - DB is corrupted
 - Credentials changed
 - You want a fresh start

### 11. Configured Superuser Profile (Important)

1. Go to Users
2. Select the superuser you've created.
3. Add: `First Name`, `Last Name`
4. Change Role → SuperUser (Important)
5. (Optional) Disable forced password change by uncheck `Is first login` checkbox.

Save changes.


### 12. Created Default Pages (auto feeder)

Navigate to `Pages` in admin panel and add the following:

| Page Code	| Page Name |
|-----------|-----------|
| accounts_roles | Account Roles |
| accounts_users	| All Users |
| audit_logs | Audit Logs |
| dashboard | Dashboard |


### 13. Configured Role Page Permissions (auto feeder)

|Role | Page | Access |
|------|-----|--------|
| SuperUser | accounts_roles | Full |
| SuperUser | accounts_users | Full |
| SuperUser | audit_logs | View Only |
| SuperUser | dashboard | Full |
| Admin | accounts_roles | Access Denied |
| Admin | accounts_users | Access Denied |
| Admin | audit_logs | View Only |
| Admin | dashboard | Full |
| Standard | accounts_roles | Access Denied |
| Standard | accounts_users | Access Denied |
| Standard | audit_logs | Access Denied |
| Standard | dashboard | Full |

---

## 🎨 Branding & UI Customization (Important)

Edit:
```text
templates/_base.html
```

Update:
- `PROJECT NAME` in `<title>` tag
- `PROJECT NAME` in navbar
- `project-name` from image `alt` attributes

Add favicon:
```text
static/images/favicon.ico
```
---

## 🎨 TailwindCSS Setup

### 18. Install Node Dependencies
```bash
npm install -D tailwindcss@3.4.18 postcss autoprefixer
```

### 19. Tailwind Configuration
Create `tailwind.config.js` in same level of `manage.py` file and add below code.

```js
module.exports = {
  content: ['./templates/**/*.html'],
  theme: {
    extend: {},
  },
  plugins: [],
}
```

### 20. Create Input CSS

Create file `static/css/input.css`.

```css
@tailwind base;
@tailwind components;
@tailwind utilities;
```

### 21. Build Tailwind CSS
Generate `static/css/output.css` css code using below command.
```bash
npx tailwindcss -i ./static/css/input.css -o ./static/css/output.css --watch
```

### 22. Update Base Template

Add above newly generated `output.css` in `_base.html` into `<head>` tag:
```html
<link rel="stylesheet" href="{% static 'css/output.css' %}">
```

Remove:
```html
<script src="https://cdn.tailwindcss.com"></script>
```

## 🔐 Permissions in Views & Templates

### 23. Views (Not required)

Add the mixin:
```
PagePermissionContextMixin
```
(after `PageAccessRequiredMixin`)

### 24. Templates

At the top:
```django
{% extends "_base.html" %}
{% load access_tags %}
```

### 25. Conditional UI Rendering (whenever needed)
```django
{% if user|has_access:"<page_name>:view" %}
  <a href="{% url '<app_name>:<page_name>' %}">
    Menu/Action/Button
  </a>
{% endif %}
```

## 📐 Page Naming Convention
If you are adding any page, make sure follow below standard naming.
- Page Name: `App Countries`
- Page Code: `<app_name>_countries`

Always prefix page codes with the app name.
---
