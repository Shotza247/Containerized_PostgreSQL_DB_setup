# 01. Conceptual Data Model

## 1. Enterprise Domain Map & High-Level Entities

The FutureMart Enterprise Data Architecture is organized into six core bounded data domains:
1. **Party / Customer Domain**: Represents individuals and corporate entities interacting with FutureMart.
2. **Product & Catalog Domain**: Hierarchical catalog, master SKUs, variants, attributes, and supplier linkages.
3. **Inventory & Warehouse Domain**: Multi-location stock levels, reservations, stock adjustments, and movements.
4. **Sales & Order Domain**: Omni-channel sales orders, line items, order status lifecycles, and channel channels.
5. **Fulfillment & Logistics Domain**: Shipments, carrier routing, pick/pack/ship workflows, and store pickups.
6. **Payment & Finance Domain**: Payment transactions, gateway tokens, receipts, invoices, and refunds.

```mermaid
erDiagram
    CUSTOMER ||--o{ CUSTOMER_ADDRESS : maintains
    CUSTOMER ||--o{ SALES_ORDER : places
    SALES_ORDER ||--|{ ORDER_ITEM : contains
    ORDER_ITEM }o--|| PRODUCT_VARIANT : references
    PRODUCT_VARIANT }o--|| PRODUCT : "variant of"
    PRODUCT ||--o{ CATEGORY : classified_under
    PRODUCT_VARIANT ||--o{ INVENTORY_BALANCE : tracked_in
    LOCATION ||--o{ INVENTORY_BALANCE : houses
    SALES_ORDER ||--o{ PAYMENT_TRANSACTION : settled_by
    SALES_ORDER ||--o{ FULFILLMENT_ORDER : fulfilled_by
    FULFILLMENT_ORDER ||--|{ FULFILLMENT_ITEM : bundles
```

---

## 2. Core Entity Definitions

### Party Domain
- **Customer**: Represents a unified customer profile across digital and in-store channels.
- **Customer Address**: Standardized shipping and billing addresses linked to a customer.

### Catalog Domain
- **Product**: Abstract product definition (e.g., "Men's Slim Fit Chino").
- **Product Variant (SKU)**: Concrete purchasable stock-keeping unit with specific size, color, barcode/UPC.
- **Category**: Recursive hierarchy for catalog taxonomy and browsing.

### Inventory Domain
- **Location**: Physical facility (Distribution Center, Regional Warehouse, Retail Store, In-Transit Hub).
- **Inventory Balance**: On-hand quantity, allocated quantity, reserved quantity, and available-to-promise (ATP) count.

### Order & Fulfillment Domain
- **Sales Order**: Central transactional record capturing order metadata, customer, channel, and financial totals.
- **Order Item**: Individual line item specifying SKU, unit price, quantity, discount, and tax.
- **Fulfillment Order**: Routing package sent to a specific warehouse or store for dispatch or customer pickup.
