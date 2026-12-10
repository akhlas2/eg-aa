-- CreateEnum
CREATE TYPE "ForecastSource" AS ENUM ('AIT', 'FALLBACK');

-- CreateEnum
CREATE TYPE "PositionDecision" AS ENUM ('OFFER', 'DEMAND', 'NONE');

-- CreateEnum
CREATE TYPE "PositionState" AS ENUM ('PLANNED', 'NOT_NEEDED', 'SUBMITTED', 'CLOSED', 'SETTLED', 'REJECTED', 'FAILED');

-- CreateTable
CREATE TABLE "forecast" (
    "id" UUID NOT NULL,
    "delivery_day" DATE NOT NULL,
    "request_id" UUID,
    "source" "ForecastSource" NOT NULL,
    "consumption_kwh" DECIMAL(14,3),
    "production_kwh" DECIMAL(14,3),
    "net_kwh" DECIMAL(14,3) NOT NULL,
    "model_version" TEXT,
    "fallback_reason" TEXT,
    "created_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "forecast_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "position" (
    "id" UUID NOT NULL,
    "delivery_day" DATE NOT NULL,
    "decision" "PositionDecision" NOT NULL,
    "quantity_kwh" DECIMAL(14,3) NOT NULL,
    "state" "PositionState" NOT NULL,
    "forecast_id" UUID NOT NULL,
    "platform" TEXT NOT NULL,
    "idempotency_key" UUID NOT NULL,
    "platform_position_id" TEXT,
    "platform_status" TEXT,
    "submitted_kwh" DECIMAL(14,3),
    "allocated_kwh" DECIMAL(14,3),
    "allocation_reason" TEXT,
    "rejection_reason" TEXT,
    "last_error" TEXT,
    "closes_at" TIMESTAMPTZ(3),
    "submitted_at" TIMESTAMPTZ(3),
    "settled_at" TIMESTAMPTZ(3),
    "created_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ(3) NOT NULL,

    CONSTRAINT "position_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "trade" (
    "id" UUID NOT NULL,
    "position_id" UUID NOT NULL,
    "platform" TEXT NOT NULL,
    "platform_trade_id" TEXT NOT NULL,
    "direction" TEXT NOT NULL,
    "from_reserve" BOOLEAN NOT NULL,
    "quantity_kwh" DECIMAL(14,3) NOT NULL,
    "price_eur_per_kwh" DECIMAL(10,5) NOT NULL,
    "amount_eur" DECIMAL(12,2) NOT NULL,
    "traded_at" TIMESTAMPTZ(3) NOT NULL,
    "created_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "trade_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "forecast_request_id_key" ON "forecast"("request_id");

-- CreateIndex
CREATE INDEX "forecast_delivery_day_idx" ON "forecast"("delivery_day");

-- CreateIndex
CREATE UNIQUE INDEX "position_delivery_day_key" ON "position"("delivery_day");

-- CreateIndex
CREATE UNIQUE INDEX "position_idempotency_key_key" ON "position"("idempotency_key");

-- CreateIndex
CREATE UNIQUE INDEX "trade_platform_platform_trade_id_key" ON "trade"("platform", "platform_trade_id");

-- AddForeignKey
ALTER TABLE "position" ADD CONSTRAINT "position_forecast_id_fkey" FOREIGN KEY ("forecast_id") REFERENCES "forecast"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "trade" ADD CONSTRAINT "trade_position_id_fkey" FOREIGN KEY ("position_id") REFERENCES "position"("id") ON DELETE RESTRICT ON UPDATE CASCADE;
