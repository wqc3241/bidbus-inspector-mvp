# Tesla Vehicle Condition Report

Tesla only. The inspector sends the seller a link; the seller signs in to Tesla on their own phone whenever they like,
and Bidbus reads the car once. Nothing in the inspection waits for it. The reading shows on both reports once it is there.

## Flow

1. On Check ID or Summary, the inspector taps **Vehicle Condition Report**. Messages opens with the seller's link
   written to the seller's number (from the appointment); the inspector taps Send. The row's value is Send link,
   Link sent, Reading, Added or Not added (with the reason). The link works for 30 days.
2. The seller opens the link: the seller app's Vehicle Condition Report page (what is read, the agreement, Connect your car),
   signs in on Tesla's page, and comes back to Reading your car, then Vehicle Condition Report added.
3. With a 17-character VIN (typed, else read from the photo), only that car is read. Another account gives
   "This account doesn't have this car".
4. The dealer report shows **Vehicle Health Status** and the seller report **Vehicle Condition Report**: odometer,
   software, battery, battery health, usable capacity, hardware, FSD, vehicle as built, features, warranty (months and
   miles left), service history (latest 3, Show all). No tire pressure, alerts, price or amounts.

## Where it runs

The Tesla app, the sign-in and the read live in the Tesla report service (`wqc3241/bidbus-tesla-report-prototype`,
seller site, `/i/<link>`). This server asks it for one link per inspection (`POST /api/inspections/{id}/tesla-link`,
status with `GET`), keeps only the link (`tesla_links`), and asks for the reading each time a report opens. Nothing from
Tesla is stored here; the service deletes a reading 30 days after the read, and the section then leaves the report.

Variables: `TESLA_REPORT_URL` (the service's seller site) and `TESLA_REPORT_KEY` (its `INTERNAL_KEY`). Without them
tapping the row says the Tesla report is not set up.
