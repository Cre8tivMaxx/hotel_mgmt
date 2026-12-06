// Copyright (c) 2025, Sahl and contributors
// For license information, please see license.txt

(() => {
    const page = frappe.pages["point-of-sale"];
    const load = page.on_page_load;
    page.on_page_load = function (wrapper) {
        load.call(this, wrapper);
        if (!frappe.model.can_create("Restaurant Order")) return;

        // ERPNext rebuilds the menu and inner toolbar when the POS shift loads.
        wrapper.page.set_secondary_action(__("Charge to Room"), () => {
            if (wrapper.pos?.frm?.doc?.items?.length) {
                frappe.msgprint(
                    __(
                        "Finish the current POS sale or clear its cart before opening a room charge."
                    )
                );
                return;
            }
            frappe.new_doc("Restaurant Order");
        });
    };
})();
