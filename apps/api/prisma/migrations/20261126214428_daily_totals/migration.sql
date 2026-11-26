-- CreateTable
CREATE TABLE "daily_total" (
    "day" DATE NOT NULL,
    "obis_code" TEXT NOT NULL,
    "kwh" DECIMAL(16,6) NOT NULL,
    "value_count" INTEGER NOT NULL,
    "billable_count" INTEGER NOT NULL,
    "updated_at" TIMESTAMPTZ(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "daily_total_pkey" PRIMARY KEY ("day","obis_code")
);
