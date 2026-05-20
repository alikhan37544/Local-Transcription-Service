# Local Transcription Service

Self-hosted A/V transcription microservices platform with GPU-accelerated inference and self-healing workers.

## Architecture

```
Client -> Nginx -> React Frontend
                -> FastAPI Gateway -> RabbitMQ -> GPU Workers
                                 -> Redis (cache/state)
```

## Hardware Requirements

- **CPU**: 8+ cores (16 recommended)
- **RAM**: 32GB+ (64GB recommended)
- **GPU**: NVIDIA with 8GB+ VRAM (16GB recommended)
- **Storage**: SSD with 50GB+ free space

## Quick Start

```bash
# 1. Copy environment
cp .env.example .env

# 2. Start services
docker compose up -d

# 3. Start monitoring (optional)
docker compose --profile monitoring up -d

# 4. Access
# Frontend: http://localhost:3000
# API: http://localhost:8000/docs
# RabbitMQ: http://localhost:15672 (transcription/change_me_in_production)
# Prometheus: http://localhost:9090
# Grafana: http://localhost:3001 (admin/admin)
```

## Project Structure

```
Local-Transcription-Service/
├── api-gateway/              # FastAPI API Gateway
│   ├── app/
│   │   ├── main.py          # Application entrypoint
│   │   ├── config.py        # Settings
│   │   ├── routes/          # API endpoints
│   │   ├── services/        # Business logic
│   │   ├── models/          # Data models
│   │   ├── schemas/         # Pydantic schemas
│   │   └── utils/           # Utilities
│   └── Dockerfile
├── workers/                  # GPU Inference Workers
│   ├── transcription/
│   │   ├── worker.py        # Self-healing worker
│   │   └── engine.py        # Whisper inference engine
│   ├── utils/
│   │   ├── vram.py          # VRAM management
│   │   ├── health.py        # Health checks
│   │   └── recovery.py      # Recovery manager
│   ├── config/
│   │   └── settings.py
│   ├── supervisor.py        # Self-healing supervisor
│   ├── Dockerfile
│   └── Dockerfile.supervisor
├── frontend/                 # React + Vite + TypeScript
│   └── src/
├── broker/                   # Message broker configs
│   ├── rabbitmq/
│   └── redis/
├── nginx/                    # Reverse proxy
├── monitoring/               # Prometheus + Grafana
├── docker-compose.yml
└── .env.example
```

## Self-Healing Cascade

The system implements a multi-layer self-healing strategy:

1. **Worker-level**: OOM detection, VRAM clearing, task retry
2. **Supervisor-level**: Container restart, health monitoring, escalation
3. **System-level**: Circuit breaker, webhook notifications

### Recovery Flow

```
Task fails -> Worker catches error
  -> VRAM force clear
  -> Retry (up to 3 attempts)
  -> If still failing: exit(1)
  -> Supervisor detects crash
  -> Clear VRAM via temp container
  -> Restart worker container
  -> If >5 restarts in 5min: escalate
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/uploads` | Upload audio file |
| POST | `/api/v1/transcriptions` | Create transcription task |
| GET | `/api/v1/transcriptions/{id}` | Get task status |
| GET | `/api/v1/transcriptions/{id}/result` | Get transcription result |
| DELETE | `/api/v1/transcriptions/{id}` | Cancel task |
| WS | `/ws/tasks/{id}` | Real-time task progress |

## Environment Variables

See `.env.example` for all configuration options.

## License

MIT
