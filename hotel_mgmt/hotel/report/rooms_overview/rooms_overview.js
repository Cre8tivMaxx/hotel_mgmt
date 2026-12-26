// Historical Rooms Overview, restored with safe formatting and Data room numbers.
frappe.query_reports["Rooms Overview"] = {
 filters:[
 {fieldname:"status",label:"Status",fieldtype:"Select",options:"\nAvailable\nReserved\nOccupied\nInspected\nPickup\nDirty\nOut of Service\nOut of Order"},
 {fieldname:"clean_status",label:"Clean Status",fieldtype:"Select",options:"\nClean\nDirty\nPickup\nInspected\nOut of Service\nOut of Order"},
 {fieldname:"room_number",label:"Room Number",fieldtype:"Data"},
 {fieldname:"room_type",label:"Room Type",fieldtype:"Link",options:"Room Type"}
 ],
 formatter(value,row,column,data,default_formatter){
  const e=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  if(!data) return default_formatter(value,row,column,data);
  if(column.fieldname==="status"){
   const colors={"Available":"background:#e6fffa;color:#0f766e","Occupied":"background:#fee2e2;color:#b91c1c","Reserved":"background:#fef3c7;color:#92400e"};
   return '<span style="padding:4px 10px;border-radius:20px;font-weight:bold;'+(colors[data.status]||"background:#f1f5f9;color:#344054")+'">'+e(data.status)+'</span>';
  }
  if(column.fieldname==="clean_status"){
   const icons={"Clean":"✔","Dirty":"🧹","Pickup":"🚪","Inspected":"🔍","Out of Service":"⚙","Out of Order":"⛔"};
   return '<span style="font-weight:bold">'+(icons[data.clean_status]||"")+' '+e(data.clean_status)+'</span>';
  }
  if(column.fieldname==="room_number") return '<span style="font-size:14px;font-weight:bold;background:#f1f5f9;padding:5px 10px;border-radius:8px">🏷 '+e(data.room_number||"-")+'</span>';
  return default_formatter(value,row,column,data);
 },
 get_datatable_options(options){options.rowHeight=45;return options;}
};
