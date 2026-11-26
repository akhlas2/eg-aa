-- CreateEnum
CREATE TYPE "MeterPointType" AS ENUM ('CONSUMER', 'PRODUCER', 'PROSUMER');

-- CreateEnum
CREATE TYPE "MeterPointStatus" AS ENUM ('ACTIVE', 'INACTIVE');

-- CreateEnum
CREATE TYPE "ReadingQuality" AS ENUM ('L1', 'L2', 'L3', 'MANUAL');

-- CreateEnum
CREATE TYPE "ImportStatus" AS ENUM ('RUNNING', 'SUCCEEDED', 'FAILED');

-- CreateTable
CREATE TABLE "meter_point" (
    "id" UUID NOT NULL,
    "octo_rt_id" TEXT NOT NULL,
    "metering_point_number" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "type" "MeterPointType" NOT NULL,
    "status" "MeterPointStatus" NOT NULL DEFAULT 'ACTIVE',
    "active_from" DATE,
    "active_until" DATE,
    "created_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updated_at" TIMESTAMPTZ(3) NOT NULL,

    CONSTRAINT "meter_point_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "meter_series" (
    "id" UUID NOT NULL,
    "meter_point_id" UUID NOT NULL,
    "obis_code" TEXT NOT NULL,
    "octo_rt_id" TEXT NOT NULL,

    CONSTRAINT "meter_series_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "reading" (
    "id" BIGSERIAL NOT NULL,
    "series_id" UUID NOT NULL,
    "interval_start" TIMESTAMPTZ(3) NOT NULL,
    "interval_end" TIMESTAMPTZ(3) NOT NULL,
    "kwh" DECIMAL(14,6) NOT NULL,
    "quality" "ReadingQuality" NOT NULL,
    "revision" INTEGER NOT NULL DEFAULT 0,
    "import_run_id" UUID,
    "imported_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "reading_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "import_run" (
    "id" UUID NOT NULL,
    "job" TEXT NOT NULL,
    "delivery_day" DATE NOT NULL,
    "status" "ImportStatus" NOT NULL,
    "started_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "finished_at" TIMESTAMPTZ(3),
    "stats" JSONB,
    "error" TEXT,

    CONSTRAINT "import_run_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "audit_log" (
    "id" BIGSERIAL NOT NULL,
    "occurred_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "request_id" TEXT,
    "actor" TEXT,
    "action" TEXT NOT NULL,
    "target" TEXT,
    "outcome" TEXT NOT NULL,
    "details" JSONB,

    CONSTRAINT "audit_log_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "meter_point_octo_rt_id_key" ON "meter_point"("octo_rt_id");

-- CreateIndex
CREATE UNIQUE INDEX "meter_point_metering_point_number_key" ON "meter_point"("metering_point_number");

-- CreateIndex
CREATE UNIQUE INDEX "meter_series_octo_rt_id_key" ON "meter_series"("octo_rt_id");

-- CreateIndex
CREATE UNIQUE INDEX "meter_series_meter_point_id_obis_code_key" ON "meter_series"("meter_point_id", "obis_code");

-- CreateIndex
CREATE INDEX "reading_interval_start_idx" ON "reading"("interval_start");

-- CreateIndex
CREATE UNIQUE INDEX "reading_series_id_interval_start_revision_key" ON "reading"("series_id", "interval_start", "revision");

-- CreateIndex
CREATE INDEX "import_run_delivery_day_idx" ON "import_run"("delivery_day");

-- CreateIndex
CREATE INDEX "audit_log_occurred_at_idx" ON "audit_log"("occurred_at");

-- CreateIndex
CREATE INDEX "audit_log_action_idx" ON "audit_log"("action");

-- AddForeignKey
ALTER TABLE "meter_series" ADD CONSTRAINT "meter_series_meter_point_id_fkey" FOREIGN KEY ("meter_point_id") REFERENCES "meter_point"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "reading" ADD CONSTRAINT "reading_series_id_fkey" FOREIGN KEY ("series_id") REFERENCES "meter_series"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "reading" ADD CONSTRAINT "reading_import_run_id_fkey" FOREIGN KEY ("import_run_id") REFERENCES "import_run"("id") ON DELETE SET NULL ON UPDATE CASCADE;
