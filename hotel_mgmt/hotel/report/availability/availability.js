// Copyright (c) 2025, Sahl and contributors
// For license information, please see license.txt

(() => {
    const roomStates = {
        ready: __("Ready now"),
        occupied: __("Occupied"),
        cleaning: __("Needs cleaning"),
        overdue: __("Departure overdue"),
        blocked: __("Unavailable"),
    };
    const calendarStates = {
        available: __("Available"),
        booked: __("Booked"),
        cleaning: __("Needs cleaning"),
        overdue: __("Departure overdue"),
        blocked: __("Unavailable"),
    };
    const nightStateByLabel = {
        Available: "available",
        Booked: "booked",
        "Needs cleaning": "cleaning",
        "Departure overdue": "overdue",
        Unavailable: "blocked",
    };
    const view = { status: "all", search: "", standard: false };
    const escape = (value) => frappe.utils.escape_html(String(value ?? ""));
    const label = (value) => escape(value);
    const count = (value) => new Intl.NumberFormat().format(value);
    const percent = new Intl.NumberFormat(undefined, {
        style: "percent",
        maximumFractionDigits: 1,
    });

    function roomCode(room) {
        const name = room.room || room.room_number || "";
        // Generated Room names append the room type, which the calendar displays separately.
        const suffix = `-${room.room_type}`;
        return room.room_type && name.length > suffix.length && name.endsWith(suffix)
            ? name.slice(0, -suffix.length)
            : name;
    }

    function renderBoard(report) {
        const host = report.$report[0];
        const columns = (report.raw_data?.columns || []).filter((column) =>
            /^night_\d{4}_\d{2}_\d{2}$/.test(column.fieldname)
        );
        const rows = (report.raw_data?.result || []).map((room) => ({
            ...room,
            code: roomCode(room),
        }));
        if (!columns.length || view.standard) {
            host.classList.remove("hotel-availability-enabled");
            host.querySelector(".hotel-availability")?.remove();
            return;
        }

        const today = frappe.datetime.get_today();
        const dateKey = (column) => column.fieldname.slice(6).replaceAll("_", "-");
        const nights = columns.map((column) => ({
            key: column.fieldname,
            date: dateKey(column),
            title: column.label,
        }));
        const start = nights[0].date;
        const end = nights[nights.length - 1].date;
        const dateLabel = (date) => frappe.datetime.str_to_user(date);
        const range = start === end ? dateLabel(start) : `${dateLabel(start)} — ${dateLabel(end)}`;
        const totals = {
            all: rows.length,
            ready: 0,
            occupied: 0,
            cleaning: 0,
            overdue: 0,
            blocked: 0,
        };
        for (const row of rows) {
            if (roomStates[row.desk_status]) totals[row.desk_status]++;
        }

        const occupied = totals.occupied + totals.overdue;
        const inService = occupied + totals.ready + totals.cleaning;
        const occupancyRatio = inService ? occupied / inService : 0;
        const occupancy = inService ? percent.format(occupancyRatio) : "—";

        const board =
            host.querySelector(".hotel-availability") || document.createElement("section");
        board.className = "hotel-availability";
        board.setAttribute("aria-label", __("Hotel operations"));
        board.innerHTML = `
			<div class="hotel-availability__hero">
				<div>
					<h2>${label(__("Hotel operations"))}</h2>
					<p dir="auto">${label(__("Room availability · {0}", [range]))}</p>
				</div>
				<div class="hotel-availability__occupancy" aria-live="polite">
					<span>${label(__("Occupancy now"))}</span>
					<strong class="hotel-availability__occupancy-ring" style="--occupancy-fill: ${
                        occupancyRatio * 100
                    }%">
						<bdi>${label(occupancy)}</bdi>
					</strong>
				</div>
				<nav aria-label="${label(__("Hotel records"))}">
					<a href="/app/reservation">${label(__("Reservations"))}</a>
					<a href="/app/housekeeping">${label(__("Housekeeping"))}</a>
				</nav>
			</div>
			<div class="hotel-availability__summary" role="group" aria-label="${label(
                __("Filter by current room status")
            )}">
				${Object.entries({ all: __("All rooms"), ...roomStates })
                    .map(
                        ([key, title]) => `
					<button type="button" data-status="${key}" aria-pressed="${key === view.status}">
						<span>${label(title)}</span><strong>${count(totals[key])}</strong>
					</button>`
                    )
                    .join("")}
			</div>
			<div class="hotel-availability__panel">
				<div class="hotel-availability__toolbar">
					<div class="hotel-availability__section">
						<h3>${label(__("Room calendar"))}</h3>
						<span data-room-count aria-live="polite"></span>
					</div>
					<div class="hotel-availability__tools">
						<input type="search" aria-label="${label(__("Find a room"))}" placeholder="${label(
            __("Find a room")
        )}" value="${escape(view.search)}">
						<div class="hotel-availability__period" role="group" aria-label="${label(__("Date range"))}">
							<button type="button" data-period="previous" aria-label="${label(
                                __("Previous period")
                            )}"><span aria-hidden="true">‹</span></button>
							<button type="button" data-period="today">${label(__("Today"))}</button>
							<button type="button" data-period="next" aria-label="${label(
                                __("Next period")
                            )}"><span aria-hidden="true">›</span></button>
						</div>
					</div>
				</div>
				<div class="hotel-availability__legend" aria-label="${label(__("Calendar legend"))}">
					${Object.entries(calendarStates)
                        .map(
                            ([key, title]) => `
						<span class="hotel-availability__key" data-tone="${key}">${label(title)}</span>`
                        )
                        .join("")}
				</div>
				<div class="hotel-availability__scroll" tabindex="0" role="region" aria-label="${label(
                    __("Room calendar")
                )}">
					<table>
						<thead><tr>
							<th scope="col" class="hotel-availability__room">${label(__("Room"))}</th>
							<th scope="col" class="hotel-availability__now">${label(__("Status now"))}</th>
							${nights
                                .map(
                                    (night) => `<th scope="col" ${
                                        night.date === today ? 'data-today="true"' : ""
                                    }>
								<time datetime="${night.date}">${label(night.title)}</time>
								${night.date === today ? `<small>${label(__("Today"))}</small>` : ""}
							</th>`
                                )
                                .join("")}
						</tr></thead>
						<tbody></tbody>
					</table>
				</div>
			</div>`;
        host.append(board);
        host.classList.add("hotel-availability-enabled");

        const tbody = board.querySelector("tbody");
        const roomCount = board.querySelector("[data-room-count]");
        const statusButtons = board.querySelectorAll("[data-status]");

        function updateRows() {
            const query = view.search.trim().toLocaleLowerCase();
            const visible = rows.filter(
                (room) =>
                    (view.status === "all" || room.desk_status === view.status) &&
                    (!query ||
                        [room.code, room.room_number, room.room, room.room_type].some((value) =>
                            String(value ?? "")
                                .toLocaleLowerCase()
                                .includes(query)
                        ))
            );
            roomCount.textContent = __("{0} of {1} rooms", [
                count(visible.length),
                count(rows.length),
            ]);
            for (const button of statusButtons) {
                button.setAttribute("aria-pressed", String(button.dataset.status === view.status));
            }
            tbody.innerHTML =
                visible
                    .map(
                        (room) => `
				<tr>
					<th scope="row" class="hotel-availability__room">
						<a href="/app/room/${encodeURIComponent(room.room)}" title="${escape(room.room)}"><bdi>${escape(
                            room.code
                        )}</bdi></a>
						<span title="${escape(room.room_type)}">${escape(room.room_type)}</span>
					</th>
					<td class="hotel-availability__now">
						<span class="hotel-availability__state" data-tone="${
                            roomStates[room.desk_status] ? room.desk_status : "unknown"
                        }">
							${label(roomStates[room.desk_status] || room.room_status)}
						</span>
					</td>
					${nights
                        .map((night) => {
                            const value = room[night.key];
                            const tone =
                                nightStateByLabel[value] ||
                                Object.keys(calendarStates).find(
                                    (key) => calendarStates[key] === value
                                );
                            const title = calendarStates[tone] || value;
                            return `<td ${night.date === today ? 'data-today="true"' : ""}>
							<span class="hotel-availability__night" data-tone="${tone || "unknown"}">${label(title)}</span>
						</td>`;
                        })
                        .join("")}
				</tr>`
                    )
                    .join("") ||
                `<tr><td class="hotel-availability__empty" colspan="${nights.length + 2}">${label(
                    __("No rooms match these filters.")
                )}</td></tr>`;
        }

        board.querySelector("input[type=search]").addEventListener("input", (event) => {
            view.search = event.target.value;
            updateRows();
        });
        board.onclick = (event) => {
            const button = event.target.closest("button");
            if (!button) return;
            if (button.dataset.status) {
                view.status =
                    view.status === button.dataset.status ? "all" : button.dataset.status;
                updateRows();
            }
            if (button.dataset.period) {
                const delta =
                    button.dataset.period === "previous" ? -nights.length : nights.length;
                report.set_filter_value(
                    "start_date",
                    button.dataset.period === "today"
                        ? today
                        : frappe.datetime.add_days(start, delta)
                );
            }
        };
        updateRows();
    }

    frappe.query_reports.Availability = {
        filters: [
            {
                fieldname: "start_date",
                label: __("Start Date"),
                fieldtype: "Date",
                default: frappe.datetime.get_today(),
                reqd: 1,
            },
            { fieldname: "days", label: __("Nights"), fieldtype: "Int", default: 7, reqd: 1 },
            {
                fieldname: "room_type",
                label: __("Room Type"),
                fieldtype: "Link",
                options: "Room Type",
            },
        ],
        onload(report) {
            const toggle = report.page.add_inner_button(__("Standard table"), () => {
                view.standard = !view.standard;
                toggle.attr("aria-pressed", String(view.standard));
                renderBoard(report);
            });
        },
        after_datatable_render() {
            renderBoard(frappe.query_report);
        },
    };
})();
