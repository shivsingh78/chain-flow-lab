/* PHASE 4 - Run as SQL administrator in ColdChainDemo after Phase 2. */
USE [ColdChainDemo];
GO
IF OBJECT_ID(N'FDE_VIEWS.AgentAuditLog', N'U') IS NULL
BEGIN
    CREATE TABLE [FDE_VIEWS].[AgentAuditLog]
    (
        [LogID] BIGINT IDENTITY(1,1) NOT NULL PRIMARY KEY,
        [TimestampUtc] DATETIME2(3) NOT NULL CONSTRAINT [DF_AgentAuditLog_TimestampUtc] DEFAULT SYSUTCDATETIME(),
        [SessionID] NVARCHAR(128) NULL,
        [NodeExecuted] NVARCHAR(80) NULL,
        [ToolName] NVARCHAR(120) NULL,
        [Content] NVARCHAR(MAX) NULL
    );
END;
GO

-- The only write exception for the agent identity: append audit rows.
GRANT INSERT ON OBJECT::[FDE_VIEWS].[AgentAuditLog] TO [USR_FDE_RO];
DENY SELECT, UPDATE, DELETE, ALTER ON OBJECT::[FDE_VIEWS].[AgentAuditLog] TO [USR_FDE_RO];
GO
