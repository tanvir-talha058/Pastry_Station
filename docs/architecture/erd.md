# Data model

`CITY` to `AUDIT_LOG` exist today (S0). Every other entity is **planned**, and shows only its key
fields; details are settled in the sprint that builds it. Roles and permissions use Django's `Group`
and `Permission`. "Outlet" in the BRD is `HUB`.

A city is a district, in one of the eight divisions. A hub is a vendor. A delivery goes to the nearest open vendor in the customer's city, measured between
the zone's and vendor's coordinates, unless the zone names one. A pickup point belongs to one vendor.

```mermaid
erDiagram
    %% core (S0)
    CITY ||--o{ HUB : has
    CITY ||--o{ ZONE : has
    CITY ||--o{ PICKUP_POINT : has
    HUB |o--o{ ZONE : "pinned to"
    HUB ||--o{ PICKUP_POINT : serves
    USER |o--o{ AUDIT_LOG : acts
    CITY {
        string division "one of 8"
        string name "en and bn"
        slug slug UK
        bool is_active
    }
    HUB {
        fk city
        string name "en and bn"
        slug slug UK
        text address
        decimal latitude
        decimal longitude
        bool is_active
    }
    ZONE {
        fk city
        fk hub "empty means nearest"
        decimal latitude
        decimal longitude
        string name "en and bn, unique in city"
        decimal delivery_fee "0 or more"
        bool is_active
    }
    PICKUP_POINT {
        fk city
        fk hub "same city"
        string name "en and bn"
        text address
        bool is_active
    }
    SITE_SETTING {
        slug key UK
        json value
        text description
        bool is_active
    }
    AUDIT_LOG {
        fk actor "null"
        string actor_label
        string action
        fk target_type "null"
        string target_id
        json changes
        text reason
        ip ip "null"
        datetime created_at
    }

    %% accounts (S0)
    USER ||--o| STAFF_SCOPE : has
    STAFF_SCOPE }o--o{ CITY : covers
    STAFF_SCOPE }o--o{ HUB : covers
    USER }o--o{ ROLE_GROUP : holds
    ROLE_GROUP }o--o{ PERMISSION : grants
    USER {
        string phone UK "+8801XXXXXXXXX"
        string name
        string email
        bool is_staff
        bool is_active
        datetime date_joined
    }
    STAFF_SCOPE {
        fk user UK
        bool all_locations
    }

    %% accounts (planned, S2)
    USER ||--o{ ADDRESS : saves
    ZONE ||--o{ ADDRESS : contains
    USER ||--o{ OCCASION : shares

    %% catalogue (planned, S1)
    CATEGORY ||--o{ PRODUCT : groups
    PRODUCT ||--|{ VARIANT : "sold as"
    PRODUCT ||--o{ PRODUCT_IMAGE : shows
    PRODUCT ||--o{ CITY_AVAILABILITY : limits
    CITY ||--o{ CITY_AVAILABILITY : limits
    PRODUCT }o--o{ ALLERGEN : contains
    DESIGN }o--o{ PRODUCT : "goes on"
    DESIGN }o--o{ CUSTOMISATION : asks
    CUSTOMISATION ||--o{ CHOICE : offers
    VARIANT {
        fk product
        string size "weight or slice"
        decimal price "never derived from weight"
    }
    DESIGN {
        string name "en and bn"
        string image
        decimal price "added to the cake"
    }
    CUSTOMISATION {
        string name "en and bn"
        string kind "one, many or text"
        bool required
        decimal price "for text"
    }
    CHOICE {
        fk customisation
        string name "en and bn"
        decimal price "added"
    }

    %% scheduling (planned, S2)
    HUB ||--o{ SLOT_CAPACITY : limits
    DELIVERY_SLOT ||--o{ SLOT_CAPACITY : "on a date"
    HUB ||--o{ BLACKOUT_DATE : closes
    SLOT_CAPACITY ||--o{ SLOT_RESERVATION : holds
    ORDER ||--o{ SLOT_RESERVATION : books
    SLOT_CAPACITY {
        fk hub
        fk slot
        date date
        int units
    }
    SLOT_RESERVATION {
        string status "hold, confirmed, released, expired"
        datetime expires_at
    }

    %% cart and orders (planned, S2)
    USER |o--o{ CART : owns
    CART ||--o{ CART_ITEM : contains
    VARIANT ||--o{ CART_ITEM : "chosen as"
    USER ||--o{ ORDER : places
    HUB ||--o{ ORDER : makes
    ORDER ||--|{ ORDER_ITEM : contains
    VARIANT ||--o{ ORDER_ITEM : "sold as"
    ORDER ||--o{ ORDER_STATUS_HISTORY : records
    QUOTATION |o--o| ORDER : becomes
    ORDER {
        string number UK
        string source "web, facebook, whatsapp, phone, outlet, corporate"
        string status
        string payment_status "derived"
        decimal tax_amount
        decimal total
        bool approved_receivable
    }
    ORDER_ITEM {
        json snapshot "names, options, prices at time of sale"
        decimal unit_price
        int quantity
    }

    %% offers (planned, S2 basic, S7 rules)
    COUPON |o--o{ ORDER : discounts

    %% payments (planned, S2)
    ORDER ||--o{ PAYMENT : "paid by"
    PAYMENT ||--o{ REFUND : "returned by"
    PAYMENT {
        string gateway "unique with gateway_txn_id"
        string gateway_txn_id
        decimal amount
        string status
        fk verified_by "null"
    }

    %% production and delivery (planned, S3 and S4)
    ORDER ||--o{ PRODUCTION_TASK : needs
    HUB ||--o{ PRODUCTION_TASK : runs
    PRODUCTION_TASK ||--o{ QUALITY_CHECK : "passes through"
    ORDER ||--o{ DELIVERY : "sent by"
    USER |o--o{ DELIVERY : rides

    %% notifications and support (planned, S4)
    MESSAGE_TEMPLATE ||--o{ NOTIFICATION : fills
    ORDER |o--o{ NOTIFICATION : triggers
    ORDER ||--o{ COMPLAINT : about
    COMPLAINT |o--o{ REFUND : "settled by"
    ORDER ||--o| REVIEW : receives

    %% inventory and finance (planned, S5 and S6)
    SUPPLIER ||--o{ PURCHASE : supplies
    PURCHASE ||--|{ PURCHASE_LINE : lists
    INGREDIENT ||--o{ PURCHASE_LINE : "bought as"
    VARIANT ||--o{ RECIPE : "made by version"
    RECIPE ||--|{ RECIPE_LINE : lists
    INGREDIENT ||--o{ RECIPE_LINE : "used in"
    INGREDIENT ||--o{ INVENTORY_TRANSACTION : moves
    HUB ||--o{ INVENTORY_TRANSACTION : stores
    HUB ||--o{ EXPENSE : spends
    HUB ||--o{ DAILY_RECONCILIATION : closes

    %% CRM (planned, S7 and S8)
    USER ||--o{ CONSENT : gives
    USER ||--o{ SUPPRESSION : "opts out"
    SEGMENT ||--o{ CAMPAIGN : targets
    COUPON |o--o{ CAMPAIGN : offers
    CAMPAIGN ||--o{ RECIPIENT : sends
    USER ||--o{ RECIPIENT : receives
```
