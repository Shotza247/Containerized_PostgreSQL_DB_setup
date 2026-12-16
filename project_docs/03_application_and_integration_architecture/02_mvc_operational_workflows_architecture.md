# 02. MVC Operational Workflows & Layered Architecture

> **Purpose:** Detailed architectural specification and visual workflow diagrams for the MVC application layer, Repository data-access patterns, and core transactional business operations across the FutureMart OLTP system.

## Table of Contents

- [1. High-Level Layered Architecture & Component Topology](#1-high-level-layered-architecture--component-topology)
- [2. Key Operational Workflows Built into the MVC Layer](#2-key-operational-workflows-built-into-the-mvc-layer)
  - [2.1 Workflow 1: Customer Onboarding & Loyalty Enrolment](#21-workflow-1-customer-onboarding--loyalty-enrolment)
  - [2.2 Workflow 2: Catalog Provisioning & Multi-Location Stock Allocation](#22-workflow-2-catalog-provisioning--multi-location-stock-allocation)
  - [2.3 Workflow 3: Atomic Order-to-Cash (O2C) Checkout & Concurrency Control](#23-workflow-3-atomic-order-to-cash-o2c-checkout--concurrency-control)
  - [2.4 Workflow 4: Concurrency & Insufficient Stock Rollback Guard](#24-workflow-4-concurrency--insufficient-stock-rollback-guard)

---

## 1. High-Level Layered Architecture & Component Topology

```mermaid
graph TD
    subgraph Client_Layer [Client & Execution Interface]
        CLI[main.py CLI Runner / Demo]
        TESTS[Automated Test Suite / Unit & Mock]
        SEED[seed_data.py Idempotent Seeder]
    end

    subgraph Controller_Layer [Controllers: Business Logic & Transaction Boundaries]
        CC["CustomerController<br/>Customer Onboarding<br/>Loyalty Status & Ledger Queries<br/>Points Accrual"]
        CatC["CatalogController<br/>Category Management<br/>Product Hierarchy & Pricing<br/>SKU & Catalog Search"]
        IC["InventoryController<br/>Multi-Location Management<br/>Real-Time Stock Availability<br/>Store/Warehouse Stock Sync"]
        OC["OrderController<br/>Atomic Checkout Transaction<br/>Pessimistic Stock Lock / Reserve<br/>Payment Settlement<br/>Shipment Dispatch & Loyalty Award"]
    end

    subgraph Repository_Layer [Repositories: Parameterized SQL & Data Access]
        PR["PartyRepository<br/>party.customer<br/>party.loyalty_*"]
        CR["CatalogRepository<br/>catalog.product<br/>catalog.category<br/>catalog.supplier"]
        IR["InventoryRepository<br/>inventory.inventory<br/>inventory.location<br/>Row-Level Locking"]
        SR["SalesRepository<br/>sales.customer_order<br/>sales.order_item<br/>sales.shipment"]
        FR["FinanceRepository<br/>finance.payment"]
    end

    subgraph Model_Layer [Domain Models: Typed Data Contracts]
        M_Party["Customer, LoyaltyAccount,<br/>LoyaltyTransaction"]
        M_Catalog["Category, Product,<br/>Supplier, ProductSupplier"]
        M_Inventory["Location, InventoryItem<br/>available_quantity"]
        M_Sales["CustomerOrder, OrderItem,<br/>Shipment"]
        M_Finance["Payment"]
    end

    subgraph Database_Layer [PostgreSQL 16 Multi-Schema Engine]
        DB_Party[("party schema")]
        DB_Catalog[("catalog schema")]
        DB_Inventory[("inventory schema")]
        DB_Sales[("sales schema")]
        DB_Finance[("finance schema")]
    end

    CLI --> CC & CatC & IC & OC
    TESTS --> CC & CatC & IC & OC
    SEED --> PR & CR & IR

    CC --> PR
    CatC --> CR
    IC --> IR & CR
    OC --> IR & SR & FR & PR & CR

    PR --> M_Party
    CR --> M_Catalog
    IR --> M_Inventory
    SR --> M_Sales
    FR --> M_Finance

    PR --> DB_Party
    CR --> DB_Catalog
    IR --> DB_Inventory
    SR --> DB_Sales
    FR --> DB_Finance
```

---

## 2. Key Operational Workflows Built into the MVC Layer

### 2.1 Workflow 1: Customer Onboarding & Loyalty Enrolment
Spans [`CustomerController`](../../controllers/customer_controller.py) and [`PartyRepository`](../../repositories/party_repo.py). Enforces case-insensitive email uniqueness and establishes a loyalty account.

```mermaid
sequenceDiagram
    autonumber
    actor Caller as Client / POS / Web
    participant CC as CustomerController
    participant PR as PartyRepository
    participant DB as PostgreSQL (party)

    Caller->>CC: register_customer(name, email, phone, opt_in_loyalty=True)
    activate CC
    CC->>PR: get_customer_by_email(email)
    PR->>DB: SELECT ... WHERE lower(email) = lower(%s)
    alt Email already registered
        DB-->>PR: Existing record
        PR-->>CC: Customer entity
        CC-->>Caller: Raise ValueError (Duplicate Email)
    else Email Available
        DB-->>PR: NULL
        PR-->>CC: None
        CC->>PR: create_customer(Customer)
        PR->>DB: INSERT INTO party.customer ... RETURNING customer_id
        DB-->>PR: customer_id = 1
        PR-->>CC: Customer(id=1, status='ACTIVE')
        
        opt Loyalty Opt-In is True
            CC->>PR: create_loyalty_account(LoyaltyAccount(customer_id=1))
            PR->>DB: INSERT INTO party.loyalty_account (customer_id, status) VALUES (1, 'ACTIVE')
            DB-->>PR: loyalty_account_id = 10
            PR-->>CC: LoyaltyAccount(id=10)
        end
        
        CC->>DB: COMMIT Transaction
        CC-->>Caller: Registration Response {customer, loyalty_account, status: 'SUCCESS'}
    end
    deactivate CC
```

---

### 2.2 Workflow 2: Catalog Provisioning & Multi-Location Stock Allocation
Spans [`CatalogController`](../../controllers/catalog_controller.py), [`InventoryController`](../../controllers/inventory_controller.py), [`CatalogRepository`](../../repositories/catalog_repo.py), and [`InventoryRepository`](../../repositories/inventory_repo.py).

```mermaid
flowchart TD
    subgraph Catalog_Provisioning [Catalog Domain Setup]
        A[Define Category<br/>e.g. 'Electronics', 'Groceries'] --> B[Register Supplier<br/>e.g. 'Apex Global Tech']
        B --> C[Create Product<br/>SKU, Name, List Price, Active Flag]
        C --> D[Link Product to Supplier<br/>catalog.product_supplier]
    end

    subgraph Location_Setup [Inventory Node Setup]
        E[Create Central DC / Warehouse<br/>location_type='WAREHOUSE']
        F[Create Retail Store Locations<br/>location_type='STORE']
    end

    subgraph Stock_Allocation [Stock Level Management]
        G[Set Stock Level<br/>InventoryController.set_stock]
        D --> G
        E --> G
        F --> G
        G --> H[(inventory.inventory<br/>ON CONFLICT UPDATE<br/>quantity_on_hand, quantity_reserved=0)]
    end
```

---

### 2.3 Workflow 3: Atomic Order-to-Cash (O2C) Checkout & Concurrency Control
Spans [`OrderController`](../../controllers/order_controller.py), coordinating across all 5 domain schemas within a single ACID transaction boundary.

```mermaid
sequenceDiagram
    autonumber
    actor Customer as Shopper / POS Terminal
    participant OC as OrderController
    participant IR as InventoryRepository
    participant CR as CatalogRepository
    participant SR as SalesRepository
    participant FR as FinanceRepository
    participant PR as PartyRepository
    participant DB as PostgreSQL Core

    Customer->>OC: checkout(customer_id, location_id, channel, currency, cart_items, payment_method)
    activate OC
    Note over OC,DB: Transaction Begins (ACID Boundary)

    loop For each Item in Cart
        OC->>IR: get_inventory_for_update(product_id, location_id)
        IR->>DB: SELECT * FROM inventory.inventory WHERE product_id=%s AND location_id=%s FOR UPDATE
        Note over DB: Pessimistic Row Lock Acquired
        DB-->>IR: InventoryItem (on_hand, reserved)
        IR-->>OC: InventoryItem
        
        alt Available Quantity < Requested Quantity
            Note over OC: Insufficient Stock Detected!
            OC->>DB: ROLLBACK Transaction
            OC-->>Customer: Raise InsufficientStockError (Atomic Abort)
        else Sufficient Stock Available
            OC->>IR: reserve_stock(product_id, location_id, quantity)
            IR->>DB: UPDATE inventory.inventory SET quantity_reserved = quantity_reserved + %s
            DB-->>IR: Success
            
            OC->>CR: get_product_by_id(product_id)
            CR->>DB: SELECT * FROM catalog.product WHERE product_id=%s
            DB-->>CR: Product (unit_price)
            CR-->>OC: Product
        end
    end

    Note over OC: All Cart Items Validated & Reserved

    OC->>SR: create_order(CustomerOrder, items)
    SR->>DB: INSERT INTO sales.customer_order ... RETURNING order_id
    SR->>DB: INSERT INTO sales.order_item (bulk / batch items)
    DB-->>SR: order_id = 50
    SR-->>OC: CustomerOrder(order_id=50, status='PENDING_PAYMENT')

    OC->>FR: create_payment(Payment(order_id=50, amount=total, status='CAPTURED'))
    FR->>DB: INSERT INTO finance.payment ... RETURNING payment_id
    DB-->>FR: payment_id = 300
    FR-->>OC: Payment(payment_id=300)

    OC->>SR: update_order_status(order_id=50, status='PAID')
    SR->>DB: UPDATE sales.customer_order SET order_status='PAID'

    loop For each Item in Cart
        OC->>IR: fulfill_reserved_stock(product_id, location_id, quantity)
        IR->>DB: UPDATE inventory.inventory SET quantity_on_hand -= qty, quantity_reserved -= qty
    end

    OC->>SR: create_shipment(Shipment(order_id=50, dispatch_loc=location_id, status='PENDING'))
    SR->>DB: INSERT INTO sales.shipment ... RETURNING shipment_id
    DB-->>SR: shipment_id = 400
    SR-->>OC: Shipment(shipment_id=400)

    opt Customer Has Active Loyalty Account
        OC->>PR: get_loyalty_account_by_customer_id(customer_id)
        PR->>DB: SELECT * FROM party.loyalty_account WHERE customer_id=%s
        DB-->>PR: LoyaltyAccount(id=10, status='ACTIVE')
        OC->>PR: create_loyalty_transaction(points = total // 10, type='EARN')
        PR->>DB: INSERT INTO party.loyalty_transaction ...
    end

    OC->>DB: COMMIT Transaction
    Note over OC,DB: Transaction Committed Atomically
    OC-->>Customer: Order Confirmation {order_id: 50, status: 'PAID', shipment_id: 400, points_awarded}
    deactivate OC
```

---

### 2.4 Workflow 4: Concurrency & Insufficient Stock Rollback Guard
Demonstrates how race conditions and inventory overdrafts are prevented via database row locks and immediate rollback:

```mermaid
stateDiagram-v2
    [*] --> CartSubmission: User submits cart
    CartSubmission --> AcquireRowLock: SELECT ... FOR UPDATE on inventory row
    
    state ConcurrencyCheck <<choice>>
    AcquireRowLock --> ConcurrencyCheck: Check (quantity_on_hand - quantity_reserved) >= requested
    
    ConcurrencyCheck --> ReserveStock: Available >= Requested
    ConcurrencyCheck --> TransactionAborted: Available < Requested
    
    ReserveStock --> ProcessOrderAndPayment: Create Order & Line Items
    ProcessOrderAndPayment --> FulfillStockAndShip: Deduct Stock & Create Shipment
    FulfillStockAndShip --> CommitTransaction: Commit All Changes
    CommitTransaction --> [*]: Order Placed (Success)
    
    TransactionAborted --> RollbackAll: DB Rollback (Locks Released)
    RollbackAll --> [*]: InsufficientStockError (No state modified)
```
