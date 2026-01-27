CREATE TABLE IF NOT EXISTS "Drivers" (
    "driver_id" serial PRIMARY KEY,
    "auto_info" bigint,
    "username" bigint,
    "age" smallint,
    "exp" integer,
    "rating" numeric(3, 2),
    "location" varchar(100),
    "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    "updated_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS "Tours" (
    "tour_id" serial PRIMARY KEY,
    "name" varchar(50),
    "path_distance" integer,
    "description" varchar(150),
    "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    "updated_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS "Customers" (
    "customer_id" serial PRIMARY KEY,
    "phone_number" bigint NOT NULL UNIQUE,
    "username" varchar(50) NOT NULL,
    "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    "updated_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS "ActiveTour" (
    "active_id" serial PRIMARY KEY,
    "tour_id" bigint NOT NULL,
    "driver_id" bigint NOT NULL,
    "customer_id" bigint NOT NULL,
    "meeting_time" time without time zone NOT NULL,
    "meeting_place" varchar(100) NOT NULL,
    "price" numeric(10, 2) NOT NULL,
    "created_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    "updated_at" timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT "ActiveTour_fk1" FOREIGN KEY ("tour_id") REFERENCES "Tours"("tour_id"),
    CONSTRAINT "ActiveTour_fk2" FOREIGN KEY ("driver_id") REFERENCES "Drivers"("driver_id"),
    CONSTRAINT "ActiveTour_fk3" FOREIGN KEY ("customer_id") REFERENCES "Customers"("customer_id")
);

CREATE INDEX IF NOT EXISTS "idx_activetour_tour_id" ON "ActiveTour" ("tour_id");
CREATE INDEX IF NOT EXISTS "idx_activetour_driver_id" ON "ActiveTour" ("driver_id");
CREATE INDEX IF NOT EXISTS "idx_activetour_customer_id" ON "ActiveTour" ("customer_id");
