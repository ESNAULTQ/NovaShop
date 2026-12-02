\set ON_ERROR_STOP on

CREATE SCHEMA IF NOT EXISTS snapshots;
CREATE SCHEMA IF NOT EXISTS olap;

COMMENT ON SCHEMA snapshots IS 'Historique dbt des dimensions de type 2';
COMMENT ON SCHEMA olap IS 'Entrepôt analytique NovaShop';

