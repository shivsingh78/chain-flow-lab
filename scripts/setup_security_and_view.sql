/*
PHASE 2 - FDE semantic views and restricted agent login.
Before execution:
  1. Replace the placeholder password below with a new, unique strong secret.
  2. Run this script as a SQL Server administrator.
  3. Select/use the ColdChainDemo database as shown.

The USR_FDE_RO account is read-only for operational data. Phase 4 grants
one narrowly scoped INSERT exception for the audit table.
*/

USE [master];
GO
IF SUSER_ID(N'USR_FDE_RO') IS NULL
BEGIN
    CREATE LOGIN [USR_FDE_RO]
    WITH PASSWORD = N'REPLACE_WITH_A_LONG_UNIQUE_PASSWORD_BEFORE_RUNNING';
END;
GO

USE [ColdChainDemo];
GO
IF SCHEMA_ID(N'FDE_VIEWS') IS NULL
    EXEC(N'CREATE SCHEMA [FDE_VIEWS] AUTHORIZATION [dbo]');
GO

CREATE OR ALTER VIEW [FDE_VIEWS].[VW_ACTIVE_FLEET]
AS
SELECT
    [TS_UTC] AS [Timestamp],
    TRY_CONVERT(FLOAT, [V_LAT]) AS [Latitude],
    TRY_CONVERT(FLOAT, [V_LON]) AS [Longitude],
    TRY_CONVERT(FLOAT, [IOT_TEMP_VAL_C]) AS [Current_Temperature_C],
    [CGO_COND_CD] AS [Cargo_Condition_Code],
    [RISK_CLS_TXT] AS [Risk_Classification],
    TRY_CONVERT(FLOAT, [DELAY_PROB_DEC]) AS [Delay_Probability],
    TRY_CONVERT(FLOAT, [PRT_CNG_LVL]) AS [Port_Congestion_Level],
    TRY_CONVERT(FLOAT, [RT_RSK_IDX]) AS [Route_Risk_Index],
    [SYS_INGEST_FLAG] AS [Ingest_Flag],
    [INGESTED_AT_UTC] AS [Ingested_At_UTC]
FROM [dbo].[TBL_SC_FLEET_HIST_RAW];
GO

IF DATABASE_PRINCIPAL_ID(N'USR_FDE_RO') IS NULL
    CREATE USER [USR_FDE_RO] FOR LOGIN [USR_FDE_RO];
GO

-- Grant the agent only the approved semantic view.
GRANT SELECT ON OBJECT::[FDE_VIEWS].[VW_ACTIVE_FLEET] TO [USR_FDE_RO];

-- Explicitly deny access to legacy/raw operational tables and writes in dbo.
DENY SELECT ON OBJECT::[dbo].[TBL_SC_FLEET_HIST_RAW] TO [USR_FDE_RO];
DENY INSERT, UPDATE, DELETE, ALTER ON SCHEMA::[dbo] TO [USR_FDE_RO];
GO
