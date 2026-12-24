# Database Documentation

## 1. Overview
The application uses MySQL. The database name used in the development configuration has been `db_diagnosis_rice_disease`; confirm the active `.env` and deployment configuration before using this name in another environment.

## 2. Entity relationship overview
The following is a conceptual overview based on the known system modules. It is not a substitute for the current database's authoritative schema or ERD.

```mermaid
erDiagram
    USER ||--o{ USER_ROLE : has
    ROLE ||--o{ USER_ROLE : assigned
    ROLE ||--o{ ROLE_PERMISSION : grants
    PERMISSION ||--o{ ROLE_PERMISSION : included
    USER ||--o{ DIAGNOSIS_HISTORY : creates
    DISEASE ||--o{ DIAGNOSIS_HISTORY : diagnosed
    DISEASE ||--o{ RULE : conclusion
    RULE ||--o{ RULE_CONDITION : contains
    SYMPTOM ||--o{ RULE_CONDITION : referenced
    USER ||--o{ FARM : owns_or_manages
    FARM ||--o{ FIELD : contains
    FIELD ||--o{ FIELD_CROP : grows
    FIELD ||--o{ CROP_MONITORING : monitored
```

> Verify every relationship, cardinality, and table name against the actual MySQL schema before treating this diagram as final.

## 3. Known table groups

| Table | Purpose |
|---|---|
| `tbl_user` | User account records |
| `tbl_role` | Role definitions |
| `tbl_user_role` | User-to-role assignments |
| `tbl_role_permission` | Role-to-permission assignments |
| `tbl_disease` | Rice disease knowledge |
| `tbl_symptom` / `tbl_symptoms` | Symptom knowledge; confirm exact table name |
| `tbl_rule` / `tbl_rules` | Expert-system rules; confirm exact table name |
| `tbl_rule_condition` / `tbl_rule_conditions` | Conditions belonging to rules; confirm exact table name |
| `tbl_treatment` | Disease treatment information |
| `tbl_prevention` | Disease prevention information |
| `diagnosis_history` | Stored diagnosis records |
| `farms` | Farm records |
| `fields` | Field records |
| `field_crops` | Crop records associated with fields |
| `crop_monitorings` | Crop monitoring records |

The names above reflect known project terminology. Confirm exact capitalization, prefixes, singular/plural forms, columns, indexes, and foreign keys from the actual database.

## 4. Data dictionary template
Complete this table for each real table:

| Column | Data type | Key | Nullable | Description |
|---|---|---|---|---|
| `id` | Confirm from schema | PK if applicable | Confirm | Record identifier |
| `created_at` | Confirm from schema | — | Confirm | Creation timestamp |

## 5. Database setup
Example database creation command (use the database name configured by your application):

```sql
CREATE DATABASE db_diagnosis_rice_disease
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

Import the project's verified SQL dump or run its migration process. Do not assume that creating the database alone creates all tables.

## 6. ERD maintenance
Recommended process:
1. Export or inspect the current schema.
2. Confirm primary keys and foreign keys.
3. Generate/update the ERD from the actual schema.
4. Add the ERD image or Mermaid diagram to this document.
5. Update this file whenever migrations change the schema.

## 7. Data integrity and security
- Use foreign keys where appropriate.
- Add indexes for frequently queried columns after measuring query patterns.
- Validate data in the application and database.
- Avoid storing plaintext passwords.
- Back up the database before schema changes.
- Never commit production data or personally identifiable farmer data to the repository.

## 8. Items to verify before release
- [ ] Exact database name per environment
- [ ] Exact table and column names
- [ ] Primary and foreign keys
- [ ] Unique constraints and indexes
- [ ] Character set and collation
- [ ] Migration/import procedure
- [ ] Backup and restore procedure
