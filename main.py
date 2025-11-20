from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
import logging
from models import WebhookPayload
from services import WebhookProcessingService
from config import settings

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Apply API - Webhook Listener",
    description="FastAPI application to listen to Supabase webhooks and execute SQL Server stored procedures",
    version="1.0.0"
)

# Initialize service
webhook_service = WebhookProcessingService()


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Apply API - Webhook Listener"
    }


@app.get("/health")
async def health_check():
    """Detailed health check endpoint"""
    return {
        "status": "healthy",
        "service": "Apply API - Webhook Listener",
        "version": "1.0.0"
    }


@app.post("/webhook/cand-job-matching")
async def webhook_listener(payload: WebhookPayload):
    """
    Webhook endpoint to listen for Supabase events on cand_job_matching table
    
    This endpoint:
    1. Receives webhook events from Supabase
    2. Validates the event (INSERT on cand_job_matching table)
    3. Checks if similarity_score >= 0.7
    4. Fetches candidate data from auto_apply_cand table
    5. Executes Usp_SC_JobSeeker_IU_ApplyJob stored procedure
    """
    try:
        logger.info(f"Received webhook payload: {payload.dict()}")
        
        # Convert Pydantic model to dict for processing
        payload_dict = payload.dict()
        
        # Process webhook (async)
        result = await webhook_service.process_webhook(payload_dict)
        
        # Return appropriate HTTP status based on result
        if result.get("success"):
            return JSONResponse(
                status_code=200,
                content=result
            )
        else:
            # Return 200 even for skipped events (similarity < 0.7) to acknowledge receipt
            # But log it appropriately
            if "below threshold" in result.get("message", ""):
                logger.info(f"Webhook processed but skipped: {result.get('message')}")
            else:
                logger.warning(f"Webhook processing failed: {result.get('message')}")
            
            return JSONResponse(
                status_code=200,  # Return 200 to acknowledge receipt, even if processing skipped
                content=result
            )
            
    except Exception as e:
        logger.error(f"Error handling webhook request: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Internal server error: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level=settings.log_level.lower()
    )