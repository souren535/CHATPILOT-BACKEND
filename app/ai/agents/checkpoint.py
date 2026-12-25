from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.core.config import settings

class CheckpointManager:
    def __init__(self):
        self.pool: AsyncConnectionPool | None = None
        self.checkpointer: AsyncPostgresSaver | None = None
        
    async def connect(self) -> None:
        if self.checkpointer is not None:
            return
        self.pool = AsyncConnectionPool(
            conninfo=settings.LANGGRAPH_DATABASE_URL,
            min_size=1,
            max_size=5,
            kwargs={
                "autocommit": True,
                "prepare_threshold": 0,
                "row_factory": dict_row,
            },
            open=False,
        )  
        
        try:
            await self.pool.open()
            await self.pool.wait()
            
            self.checkpointer = AsyncPostgresSaver(self.pool) 
            
            await self.checkpointer.setup()
            
        except Exception:
            await self.pool.close()
            self.pool = None
            self.checkpointer = None
            raise
    
    async def disconnect(self) ->None:
        if self.pool is not None:
            await self.pool.close()
            
        self.pool = None
        self.checkpointer = None
        
        
    def get_checkpointer(self) -> AsyncPostgresSaver:
        if self.checkpointer is None:
            raise RuntimeError(
                "LangGraph Checkpointer is not initialized ."
            )
        
        return self.checkpointer
    

checkpoint_manager = CheckpointManager()
