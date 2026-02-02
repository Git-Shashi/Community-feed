# Community Feed

A full-stack Reddit-style community feed with nested comments, real-time karma tracking, and JWT authentication.

## 🚀 Live Demo

| | URL |
|--|-----|
| **Frontend** | https://communityfeed-pi.vercel.app |
| **Backend API** | https://community-feed-3.onrender.com/api |

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Django 6.0, Django REST Framework, PostgreSQL |
| Frontend | React 19, Vite 7, Tailwind CSS 4 |
| Auth | JWT (djangorestframework-simplejwt) |
| Database | PostgreSQL (Neon) |

## Features

- ✅ Create posts and nested comments (threaded replies)
- ✅ Like/unlike posts and comments
- ✅ Real-time 24-hour karma leaderboard
- ✅ JWT authentication (login/register)
- ✅ Optimistic UI updates
- ✅ Red heart indicator for liked content

---

## Getting Started (Local Development)

### Prerequisites

- Python 3.11+
- Node.js 18+
- PostgreSQL database (or use Neon)

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd community-feed
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env with your database URL and secret key
```

**.env file:**
```env
DATABASE_URL=postgresql://user:password@host:5432/dbname
DJANGO_SECRET_KEY=your-secret-key-here
DJANGO_DEBUG=True
```

```bash
# Run migrations
python manage.py migrate

# Create superuser (optional)
python manage.py createsuperuser

# Start server
python manage.py runserver 8000
```

Backend runs at: **http://localhost:8000**

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Create .env file (optional - defaults to localhost:8000)
echo "VITE_API_URL=http://localhost:8000/api" > .env

# Start development server
npm run dev
```

Frontend runs at: **http://localhost:5173**

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register/` | Register new user |
| POST | `/api/auth/login/` | Login (returns JWT) |
| GET | `/api/auth/me/` | Get current user |

### Posts
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/posts/` | List all posts |
| POST | `/api/posts/` | Create post (auth required) |
| GET | `/api/posts/{id}/` | Get post with comments |
| POST | `/api/posts/{id}/like/` | Like post |
| DELETE | `/api/posts/{id}/like/` | Unlike post |

### Comments
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/posts/{id}/comments/` | Create comment |
| POST | `/api/comments/{id}/like/` | Like comment |
| DELETE | `/api/comments/{id}/like/` | Unlike comment |

### Leaderboard
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/leaderboard/` | Top 5 users (24h karma) |

---

## Project Structure

```
community-feed/
├── backend/
│   ├── config/           # Django settings
│   ├── core/             # Main app
│   │   ├── models.py     # User, Post, Comment, Event
│   │   ├── views.py      # API views
│   │   ├── serializers.py
│   │   ├── services.py   # Business logic
│   │   └── urls.py
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/   # React components
│   │   ├── pages/        # Page components
│   │   ├── context/      # Auth context
│   │   └── services/     # API client
│   ├── package.json
│   └── vite.config.js
├── README.md
└── EXPLAINER.md
```

---

## Deployment

### Live URLs

- **Frontend:** https://communityfeed-pi.vercel.app
- **Backend:** https://community-feed-3.onrender.com

### Backend (Render)

1. Push to GitHub
2. Connect to Render
3. Set environment variables:
   - `DATABASE_URL`
   - `DJANGO_SECRET_KEY`
   - `DJANGO_DEBUG=False`
   - `CORS_ALLOWED_ORIGINS=https://communityfeed-pi.vercel.app`

### Frontend (Vercel)

1. Push to GitHub
2. Connect to Vercel
3. Set environment variable:
   - `VITE_API_URL=https://community-feed-3.onrender.com/api`

---

## License

MIT

