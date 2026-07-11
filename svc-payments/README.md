# Payments Service (`svc-payments`)

Processes payments, vaults payment methods, and integrates with external gateways.

## Purpose

- Accept payment authorizations and captures
- Manage payment instruments securely
- Publish events to billing and order services

## Structure

- `src/` - service implementation
- `tests/` - unit and integration tests

## Deployment

Use Azure Container Apps or AKS with network isolation and secrets management.
