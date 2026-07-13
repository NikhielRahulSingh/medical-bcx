# from .get import get_patient_tool
# from .insert import insert_patient_tool
# from .update import update_patient_tool
# from .delete import delete_patient_tool
# from .search import search_patients_tool
from .sql_tool import sql_tool
# PATIENT_TOOLS = [
#     get_patient_tool,
#     insert_patient_tool,
#     update_patient_tool,
#     delete_patient_tool,
#     search_patients_tool,
#     sql_tool,
# ]

PATIENT_TOOLS = [sql_tool]