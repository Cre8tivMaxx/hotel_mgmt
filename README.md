### Hotel Management

Hotel management system

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch main
bench --site <site> install-app hotel_mgmt
```

### Small-hotel setup

1. Assign **Front Desk** to reception users. Give them access to the relevant ERPNext customers and service items. Add the appropriate ERPNext sales or accounts permissions to users who invoice or receive payments.
2. Set the ERPNext company, the room-night service item and (optionally) the walk-in customer in **Hotel Settings**. Enter room rates in that company's currency.
3. Create room types with base rates, then create rooms. A room-specific rate overrides the base rate when the reservation has no manually entered rate.
4. Use **Front Desk → Availability** to find rooms for the stay. Save and confirm the reservation to block those nights. Check-out day is available for a new arrival. The **Room Status Now** and **Cleaning Status Now** columns show the current operational state.
5. Use **Cancel Reservation** to release a confirmed booking before arrival. Users need both the workflow role and the effective **Cancel** permission for Reservation. At arrival, use **Checked In**. At departure, use **Check out**. Completing the generated housekeeping record with **Clean** or **Inspected** makes the room ready again.
6. Open or create the draft **Sales Invoice** from the checked-out reservation. Review taxes and submit the invoice, then use ERPNext **Payment Entry** to record collections. Reopening the reservation action returns the existing invoice while it is active.

The reservation covers one room. For a walk-in, enter the guest's name and confirm a new booking for the arrival date. Billing uses the customer on the reservation, then the ERPNext customer linked to the guest profile, then the configured walk-in customer. A named customer is preferable for outstanding balances.

### Upgrade

Run `bench --site <site> migrate` on a test site first. Check current reservations, front desk roles, and invoice settings before rollout. Previously created invoices without a Hotel Reservation link require manual reconciliation before using the invoice action for those stays. Existing reservations keep their record names. For testing, create a few new rooms and future reservations manually. The repository's old demo records are kept under `hotel_mgmt/demo_data`.

### Hotel demonstration data

Run from the bench that hosts the `hotel` test site after configuring Hotel Settings and creating at least one active room. The command uses the standard Reservation workflow.

```bash
bench --site hotel execute hotel_mgmt.demo_data.seed.run
```

The command creates four fictional customers with generated portraits and dedicated rooms numbered `HOTEL-DEMO-101` through `HOTEL-DEMO-104`. It uses the current site date to create a checked-in stay, a future confirmed reservation, a completed stay with a housekeeping task and draft invoice, and a draft reservation. Review the results in **Customer**, **Room Image View**, **Reservation**, **Availability**, and **Housekeeping**. Running the command again returns the existing records and preserves changes made during the demonstration.

### Booking.com channel demo

On the `hotel` test site, open the **Reservation** list with the **System Manager** and **Front Desk** roles and select **Channel Booking Demo**. The first event creates a dedicated `HOTEL-DEMO-901` room using an existing room type. Copy the **External Booking Reference** from the reservation for subsequent events.

Run **Create** twice with the same reference to see a single confirmed reservation. Use **Modify** to move the same reservation to different dates, then **Cancel** to release the nights. Check the changes in **Availability**. The simulator uses fictional guest data and runs locally on the test site.

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/hotel_mgmt
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### CI

This app can use GitHub Actions for CI. The following workflows are configured:

- CI: Installs this app and runs unit tests on every push to `develop` branch.
- Linters: Runs [Frappe Semgrep Rules](https://github.com/frappe/semgrep-rules) and [pip-audit](https://pypi.org/project/pip-audit/) on every pull request.


### License

mit
