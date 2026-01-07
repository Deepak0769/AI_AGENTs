"""
N8N Service - Integration with N8N workflow automation
"""
import httpx
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class N8NService:
    """Service for interacting with N8N workflow automation platform"""
    
    def __init__(self, base_url: str = "http://localhost:5678", api_key: Optional[str] = None):
        """
        Initialize N8N service
        
        Args:
            base_url: Base URL for N8N instance
            api_key: API key for authentication (if required)
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.client = None
        self._enabled = False  # Disabled by default if N8N not available
        
    async def __aenter__(self):
        """Async context manager entry"""
        self.client = httpx.AsyncClient(timeout=30.0)
        # Test connection
        try:
            await self.health_check()
            self._enabled = True
        except Exception as e:
            logger.warning(f"N8N service not available: {e}")
            self._enabled = False
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.client:
            await self.client.aclose()
            
    async def close(self):
        """Close the HTTP client"""
        if self.client:
            await self.client.aclose()
            
    async def health_check(self) -> Dict[str, Any]:
        """
        Check if N8N service is healthy
        
        Returns:
            Dictionary with health status
        """
        if not self.client:
            self.client = httpx.AsyncClient(timeout=30.0)
            
        try:
            response = await self.client.get(f"{self.base_url}/healthz")
            if response.status_code == 200:
                self._enabled = True
                return {
                    "status": "healthy",
                    "available": True,
                    "message": "N8N service is running"
                }
            else:
                self._enabled = False
                return {
                    "status": "unhealthy",
                    "available": False,
                    "message": f"N8N returned status {response.status_code}"
                }
        except Exception as e:
            self._enabled = False
            logger.debug(f"N8N health check failed: {e}")
            return {
                "status": "unavailable",
                "available": False,
                "message": str(e)
            }
            
    async def get_workflow_list(self) -> List[Dict[str, Any]]:
        """
        Get list of available workflows
        
        Returns:
            List of workflow objects
        """
        if not self._enabled:
            logger.warning("N8N service not enabled")
            return []
            
        try:
            headers = {}
            if self.api_key:
                headers["X-N8N-API-KEY"] = self.api_key
                
            response = await self.client.get(
                f"{self.base_url}/api/v1/workflows",
                headers=headers
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('data', [])
            else:
                logger.error(f"Failed to get workflows: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error getting workflow list: {e}")
            return []
            
    async def execute_workflow(
        self,
        workflow_id: str,
        data: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute a workflow
        
        Args:
            workflow_id: ID of the workflow to execute
            data: Input data for the workflow
            
        Returns:
            Execution result
        """
        if not self._enabled:
            return {
                "success": False,
                "error": "N8N service not available"
            }
            
        try:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["X-N8N-API-KEY"] = self.api_key
                
            response = await self.client.post(
                f"{self.base_url}/api/v1/workflows/{workflow_id}/execute",
                json=data or {},
                headers=headers
            )
            
            if response.status_code in (200, 201):
                return {
                    "success": True,
                    "data": response.json()
                }
            else:
                return {
                    "success": False,
                    "error": f"Execution failed with status {response.status_code}"
                }
                
        except Exception as e:
            logger.error(f"Error executing workflow: {e}")
            return {
                "success": False,
                "error": str(e)
            }
            
    async def get_workflow_status(self, execution_id: str) -> Dict[str, Any]:
        """
        Get status of a workflow execution
        
        Args:
            execution_id: ID of the execution
            
        Returns:
            Status information
        """
        if not self._enabled:
            return {
                "status": "unavailable",
                "message": "N8N service not available"
            }
            
        try:
            headers = {}
            if self.api_key:
                headers["X-N8N-API-KEY"] = self.api_key
                
            response = await self.client.get(
                f"{self.base_url}/api/v1/executions/{execution_id}",
                headers=headers
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                return {
                    "status": "error",
                    "message": f"Failed to get status: {response.status_code}"
                }
                
        except Exception as e:
            logger.error(f"Error getting workflow status: {e}")
            return {
                "status": "error",
                "message": str(e)
            }
            
    async def cancel_workflow(self, execution_id: str) -> bool:
        """
        Cancel a running workflow execution
        
        Args:
            execution_id: ID of the execution to cancel
            
        Returns:
            True if successful, False otherwise
        """
        if not self._enabled:
            return False
            
        try:
            headers = {}
            if self.api_key:
                headers["X-N8N-API-KEY"] = self.api_key
                
            response = await self.client.post(
                f"{self.base_url}/api/v1/executions/{execution_id}/stop",
                headers=headers
            )
            
            return response.status_code in (200, 204)
            
        except Exception as e:
            logger.error(f"Error canceling workflow: {e}")
            return False
    
    async def trigger_webhook_direct(self, payload: Dict[str, Any], webhook_path: str = "trigger") -> Dict[str, Any]:
        """
        Trigger n8n webhook at /webhook/trigger endpoint
        
        Args:
            payload: Data to send to the webhook
            webhook_path: Webhook path (default: "trigger")
            
        Returns:
            Webhook execution result with itinerary data
        """
        if not self.client:
            self.client = httpx.AsyncClient(timeout=60.0)  # Longer timeout for itinerary generation
        
        try:
            webhook_url = f"{self.base_url}/webhook/{webhook_path}"
            
            logger.info(f"🔗 Calling n8n webhook: {webhook_url}")
            logger.info(f"📤 Payload: destination={payload.get('destination')}, days={payload.get('days')}")
            
            response = await self.client.post(
                webhook_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Itinerary-Agent/1.0"
                },
                timeout=60.0  # 60 second timeout for complex workflows
            )
            
            if response.status_code in (200, 201):
                try:
                    data = response.json()
                    logger.info(f"✅ n8n webhook response received - status: {response.status_code}")
                    return {
                        "success": True,
                        "data": data,
                        "source": "n8n_webhook",
                        "status_code": response.status_code
                    }
                except Exception as json_error:
                    # Webhook returned non-JSON response
                    logger.warning(f"⚠️ n8n webhook returned non-JSON: {response.text[:200]}")
                    return {
                        "success": True,
                        "data": {"message": "Webhook triggered", "raw_response": response.text[:500]},
                        "source": "n8n_webhook",
                        "status_code": response.status_code
                    }
            else:
                logger.error(f"❌ n8n webhook failed - status: {response.status_code}, body: {response.text[:200]}")
                return {
                    "success": False,
                    "error": f"Webhook returned status {response.status_code}",
                    "details": response.text[:500]
                }
                
        except httpx.TimeoutException as timeout_error:
            logger.error(f"⏱️ n8n webhook timeout after 60s: {timeout_error}")
            return {
                "success": False,
                "error": "Webhook timeout - workflow took too long",
                "details": str(timeout_error)
            }
        except httpx.ConnectError as connect_error:
            logger.error(f"🔌 Cannot connect to n8n at {self.base_url}: {connect_error}")
            return {
                "success": False,
                "error": "Cannot connect to n8n - ensure n8n is running",
                "details": str(connect_error)
            }
        except Exception as e:
            logger.error(f"❌ n8n webhook error: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": type(e).__name__
            }
    
    async def trigger_workflow(self, workflow_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Trigger a workflow via webhook (legacy method - kept for compatibility)
        
        Args:
            workflow_name: Name/identifier of the workflow webhook
            payload: Data to send to the webhook
            
        Returns:
            Workflow execution result
        """
        # Use the new direct trigger method
        return await self.trigger_webhook_direct(payload, webhook_path=workflow_name)


# Singleton instance
n8n_service = N8NService()
