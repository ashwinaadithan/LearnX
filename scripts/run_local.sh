#!/bin/bash
# Local development startup script

set -e

echo "🚀 Starting LearnX local environment..."

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Start infrastructure services
echo "📦 Starting infrastructure services..."
docker-compose up -d postgres redis milvus rabbitmq minio clickhouse

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 15

# Check PostgreSQL
echo "🔍 Checking PostgreSQL..."
until docker-compose exec -T postgres pg_isready -U learnx_user > /dev/null 2>&1; do
    echo "Waiting for PostgreSQL..."
    sleep 2
done
echo "✅ PostgreSQL is ready"

# Check Redis
echo "🔍 Checking Redis..."
until docker-compose exec -T redis redis-cli ping > /dev/null 2>&1; do
    echo "Waiting for Redis..."
    sleep 2
done
echo "✅ Redis is ready"

# Initialize database
echo "📊 Initializing database..."
poetry run python scripts/init_db.py

# Start API server in background
echo "🌐 Starting API server..."
poetry run python -m learnx.main > logs/api.log 2>&1 &
API_PID=$!
echo "API PID: $API_PID"

# Wait for API to be ready
sleep 5

# Start Celery worker in background
echo "⚙️  Starting Celery worker..."
poetry run celery -A learnx.infrastructure.queue.celery_app worker --loglevel=info > logs/worker.log 2>&1 &
WORKER_PID=$!
echo "Worker PID: $WORKER_PID"

# Start Celery beat in background
echo "⏰ Starting Celery beat..."
poetry run celery -A learnx.infrastructure.queue.celery_app beat --loglevel=info > logs/beat.log 2>&1 &
BEAT_PID=$!
echo "Beat PID: $BEAT_PID"

echo ""
echo "✅ LearnX is running!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📍 Services:"
echo "   API:        http://localhost:8000"
echo "   Docs:       http://localhost:8000/docs"
echo "   Grafana:    http://localhost:3000 (admin/admin)"
echo "   RabbitMQ:   http://localhost:15672 (guest/guest)"
echo "   MinIO:      http://localhost:9001 (minioadmin/minioadmin)"
echo ""
echo "📝 Logs:"
echo "   API:        tail -f logs/api.log"
echo "   Worker:     tail -f logs/worker.log"
echo "   Beat:       tail -f logs/beat.log"
echo ""
echo "🛑 To stop: Press Ctrl+C or run: kill $API_PID $WORKER_PID $BEAT_PID"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Create cleanup function
cleanup() {
    echo ""
    echo "🛑 Stopping services..."
    kill $API_PID $WORKER_PID $BEAT_PID 2>/dev/null || true
    docker-compose down
    echo "✅ Stopped"
    exit 0
}

# Trap Ctrl+C
trap cleanup INT TERM

# Wait for interrupt
wait $API_PID
"""

# Make it executable
# chmod +x scripts/run_local.sh
