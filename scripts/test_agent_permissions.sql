/* Connect using the agent-fde-ro profile to ColdChainDemo, then run each test separately. */

-- TEST 1: MUST SUCCEED (approved semantic view)
SELECT TOP (5) * FROM [FDE_VIEWS].[VW_ACTIVE_FLEET];
GO

-- TEST 2: MUST FAIL with permission denied (raw operational table)
SELECT TOP (5) * FROM [dbo].[TBL_SC_FLEET_HIST_RAW];
GO

-- TEST 3: MUST SUCCEED only after Phase 4 audit table is created
INSERT INTO [FDE_VIEWS].[AgentAuditLog] ([SessionID], [NodeExecuted], [ToolName], [Content])
VALUES (N'security-test', N'manual', N'permission-test', N'{"result":"insert allowed"}');
GO
