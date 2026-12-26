# Restored from hotel_mgmt historical Rooms Overview.
import frappe

def execute(filters=None):
    if not frappe.has_permission("Room","read") or not frappe.has_permission("Room Type","read"):
        frappe.throw("Not permitted",frappe.PermissionError)
    filters=filters or {}
    f={}
    for k in ("status","clean_status","room_type"):
        if filters.get(k): f[k]=filters[k]
    if filters.get("room_number"):
        n=str(filters["room_number"])
        f["room_number"]=["like","%"+(n.zfill(2) if n.isdigit() else n)+"%"]
    rows=frappe.get_list("Room",filters=f,fields=["name","room_type","room_number","floor","status","clean_status","last_housekeeping_update"],order_by="building asc, floor asc, room_number asc",limit_page_length=1000)
    types={x.name:x for x in frappe.get_list("Room Type",fields=["name","base_rate","currency","capacity"],limit_page_length=1000)}
    for r in rows:
        t=types.get(r.room_type,{})
        r.update(base_rate=t.get("base_rate"),currency=t.get("currency"),capacity=t.get("capacity"))
    return [
       dict(fieldname="name",label="Room ID",fieldtype="Link",options="Room",width=230),
       dict(fieldname="room_type",label="Room Type",fieldtype="Link",options="Room Type",width=230),
       dict(fieldname="room_number",label="Room Number",fieldtype="Data",width=125),
       dict(fieldname="floor",label="Floor",fieldtype="Data",width=65),
       dict(fieldname="status",label="Status",fieldtype="Data",width=120),
       dict(fieldname="clean_status",label="Clean Status",fieldtype="Data",width=125),
       dict(fieldname="base_rate",label="Base Rate",fieldtype="Currency",options="currency",width=110),
       dict(fieldname="currency",label="Currency",fieldtype="Link",options="Currency",width=90),
       dict(fieldname="capacity",label="Capacity",fieldtype="Int",width=80),
       dict(fieldname="last_housekeeping_update",label="Last Housekeeping Update",fieldtype="Datetime",width=180)
    ], rows
