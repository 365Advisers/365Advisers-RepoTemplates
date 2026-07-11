# svc-auth

Microservicio de autenticación de ejemplo para 365 Advisers.

## Propósito

- Exponer un endpoint de salud para validación operativa
- Servir como base para extender el modelo de microservicios
- Preparar la ruta de despliegue continuo hacia Azure Container Apps

## Estructura

- `src/` - código del servicio
- `Dockerfile` - definición del contenedor
- `requirements.txt` - dependencias de Python

## Despliegue

Este servicio se despliega en Azure Container Apps usando Azure Container Registry y GitHub Actions.

## Endpoints

- `/` devuelve un saludo base
- `/health` devuelve el estado del servicio
