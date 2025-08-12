from HOA_Verified import constants, utils
from rest_framework.response import Response
from rest_framework import status
from celery.result import AsyncResult
from rest_framework.views import APIView

class TaskStatusView(APIView):
    """
    View to check the status of a Celery task by its task_id.

    This view retrieves the current status of a Celery task. It handles three states:
    - SUCCESS: Returns the result of the task.
    - FAILURE: Returns the error message for the failed task.
    - Any other intermediate state (PENDING, STARTED, etc.): Returns the current state.

    Methods:
        get: Fetches and returns the status of the task.
    """
    def get(self, request, task_id, *args, **kwargs):
        """
        Retrieves the current status of the Celery task with the provided task_id.

        Args:
            request: The HTTP request object.
            task_id (str): The unique identifier of the Celery task.

        Returns:
            Response: A JSON response containing the status of the task and, if completed, the result or error message.
        """
        result = AsyncResult(task_id)

        if result.state == "SUCCESS":
            data = {
                "status": "completed",
                "result": result.result
            }
            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_CREATED_SUCCESS"],
                data=data,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        elif result.state == "FAILURE":
            return utils.success_response(
                message=str(result.info),
                data={"status": "failed"},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                api_status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        else:
            # Pending, started, or any other intermediate state
            return utils.success_response(
                message="Task is in state: {}".format(result.state),
                data={"status": result.state},
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )
