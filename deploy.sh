#!/usr/bin/env bash
set -e

RELEASE_NAME="two-tier-app"
NAMESPACE="lrm2f8"
CHART_PATH="./helm/two-tier-application"

echo "Validating Helm chart..."
helm lint "$CHART_PATH"

echo "Deploying your app: $RELEASE_NAME, to: $NAMESPACE namespace..."

helm upgrade --install "$RELEASE_NAME" "$CHART_PATH" --namespace "$NAMESPACE" --create-namespace

echo "Checking the deployed resources..."
kubectl get all,hpa -n "$NAMESPACE"