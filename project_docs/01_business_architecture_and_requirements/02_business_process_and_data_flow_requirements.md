# 02. Business Process & Data Flow Requirements

## 1. Core End-to-End Business Processes

### 1.1 Order-to-Cash (O2C) Omni-channel Data Flow
The Order-to-Cash process spans online storefronts, physical POS terminals, fraud check, payment gateway settlement, and distributed order management (DOM).

```mermaid
sequenceDiagram
    autonumber
    actor Customer
    participant Channel as Sales Channel (POS / Web / Mobile)
    participant Gateway as API & Order Service
    participant Inventory as Inventory Domain (PostgreSQL)
    participant Payment as Payment Gateway
    participant Fulfillment as Fulfillment & Logistics (WMS)

    Customer->>Channel: Place Order (Items, Address, Payment Info)
    Channel->>Gateway: Submit Order Payload
    Gateway->>Inventory: Acquire Stock Lock / Reserve Inventory
    alt Stock Available
        Inventory-->>Gateway: Reservation Confirmed (Hold TTL = 15m)
        Gateway->>Payment: Authorize Payment
        Payment-->>Gateway: Payment Authorized
        Gateway->>Inventory: Commit Stock Decrement (Atomic Txn)
        Gateway->>Fulfillment: Dispatch Fulfillment Order
        Gateway-->>Channel: Order Placed (Order UUID, Status: CONFIRMED)
        Channel-->>Customer: Order Receipt & Notification
    else Stock Unavailable
        Inventory-->>Gateway: Insufficient Stock
        Gateway-->>Channel: Order Rejected (Item Out of Stock)
        Channel-->>Customer: Notification to update cart
    end
```

### 1.2 Procure-to-Pay (P2P) & Inbound Inventory Flow
1. **Purchase Order Generation**: Procurement system creates Purchase Order (PO) with Supplier, SKUs, Expected Delivery Date, and Target Location (Warehouse/Store).
2. **Goods Receipt**: Logistics team scans incoming pallets at distribution center (DC), verifying against PO.
3. **Inventory Reclassification**: Status updates from `In-Transit` -> `In-Receiving / QC` -> `Available-to-Promise (ATP)`.
4. **Three-Way Matching**: Automated reconciliation of PO, Goods Receipt Note (GRN), and Vendor Invoice before payment approval.

---

## 2. Functional Data Flow Requirements Matrix

| Business Domain | Required Data Flows | Latency SLA | Consistency Model | Critical Constraints |
| :--- | :--- | :--- | :--- | :--- |
| **Customer Management** | Unified Profile updates, Address book, Loyalty points accrual & redemption | < 100ms | Strong Consistency (ACID) | Zero duplicate primary identifiers; PII encryption at rest |
| **Product / Catalog** | SKU creation, Category hierarchy, Multi-currency pricing, Asset metadata | < 500ms | Read-Heavy, Cacheable | Versioned pricing; Audited changes |
| **Inventory Management** | Stock reservation, Real-time location balances (Warehouse/Store/In-Transit), Stock adjustments | < 50ms | Strict Serializable / Row-Level Locking | No negative inventory; Optimistic/Pessimistic concurrency |
| **Order Processing** | Cart checkout, Order creation, Line-item fulfillment routing, Status transitions | < 200ms | Strong ACID Transactional Boundary | Atomic multi-table writes (`sales.customer_order`, `sales.order_item`, `finance.payment`) |
| **Payment & Billing** | Tokenized payment authorization, Capture, Refund, Ledger entries | < 1s | Strong Consistency + Idempotency | PCI-DSS Compliance; Idempotency keys on all payment calls |
