import sys
import os
import datetime
from datetime import datetime as dt, timedelta
from enum import IntEnum

current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

from java import *

class ModbusReadReq:
    def __init__(
        self,
        code: int,
        address: int,
        qty: int,
        slaveId: int = None,
        maxRetry: int = None,
        retryDelay: int = None
    ):
        self.code = code
        self.address = address
        self.qty = qty
        self.slaveId = slaveId
        self.maxRetry = maxRetry
        self.retryDelay = retryDelay


def boot():
    tc = base.traceContext()
    base.logInfo(tc, "Script-py boot enter")

    # Find the global cached value named "name".
    # If it is None, set the global cached value "name" to false.
    if base.getGlobalValue("name") == None:
        base.setGlobalValue("name", "false")

    # Create a thread to execute a script method.
    thread.createThread(
        "scheduler_postOrder",
        "scheduler_postOrder_start"
    )

    # Listen for Falcon task events.
    entityExt.extAfterUpdating(
        "FalconTaskRecord",
        "onFalconTaskRecordCreateUpdate"
    )


def scheduler_postOrder_start():
    # Create a scheduled timer to execute a script method.
    base.scheduledAtFixedDelay(
        "scheduler_postOrder_start",
        3000,
        post_order
    )


def post_order(counter: int):
    tc = base.traceContext()
    base.logDebug(tc, f"post_order counter = {counter}")

    try:
        plc_id = "TEST_MODBUS_PLC"  # Modbus IP/device name
        slave_id = 1  # Modbus master/slave service slave ID
        modbus_off_set = 10  # Signal read address
        length = 1

        # Data type:
        # 0x: Read coils
        # 1x: Read discrete registers
        # 3x: Read input registers
        # 4x: Read holding registers
        modbus_addr_type = 3

        read_req = ModbusReadReq(
            modbus_addr_type,
            modbus_off_set,
            length,
            slave_id
        )

        # Modbus read script method.
        modus_value_list = plc.modbusRead(
            tc,
            plc_id,
            read_req
        )

        base.logInfo(
            tc,
            f"read post_order from PLC={plc_id}, "
            f"modus_value_list={modus_value_list}"
        )

        # Stop safely if Modbus returns no values.
        if not modus_value_list:
            base.logError(
                tc,
                f"No Modbus values returned from PLC={plc_id}",
                None
            )
            return

        # Get the first Modbus value.
        single_value = modus_value_list[0]

        # Get the global cached value named "name".
        flag = base.getGlobalValue("name")

        base.logInfo(
            tc,
            f"single_value = {single_value}, name = {flag}"
        )

        if single_value == 1 and flag != "true":
            def_label = "test1"

            input_params = {
                "pickUpLoc": "AP3",  # Robot target station
                "dropOffLoc": "AP17"  # Robot target station
            }

            task_id = falcon.runTaskByLabelAsync(
                tc,
                def_label,
                input_params
            )

            if task_id is None:
                base.logError(
                    tc,
                    f"Could not create Falcon task {def_label}",
                    None
                )
                return

            base.setGlobalValue("name", "true")

            base.logInfo(
                tc,
                f"Created {def_label} task, "
                f"PLC={plc_id}, taskId={task_id}"
            )

    except Exception as e:
        base.logError(
            tc,
            f"post_order exception = {e}",
            e
        )

    finally:
        base.logInfo(tc, "=====")


# Listen for Falcon task creation status.
def onFalconTaskRecordCreateUpdate(
    tc: dict,
    em: dict,
    ids: list[str],
    oldValues: list[dict],
    newValues: list[dict]
):
    base.logInfo(
        tc,
        f"oldValues = {base.jsonToString(oldValues)}"
    )

    base.logInfo(
        tc,
        f"newValues = {base.jsonToString(newValues)}"
    )

    terminal_statuses = {
        FalconTaskRecordStatus.Error.value,
        FalconTaskRecordStatus.Finished.value,
        FalconTaskRecordStatus.Cancelled.value,
        FalconTaskRecordStatus.Failed.value
    }

    for i in range(len(ids)):
        base.logInfo(tc, f"newValues = {newValues[i]}")
        base.logInfo(tc, f"status = {oldValues[i]['status']}")
        base.logInfo(tc, f"status = {newValues[i]['status']}")

        if newValues[i]["defLabel"] == "test1":
            if newValues[i]["status"] in terminal_statuses:
                base.logInfo(
                    tc,
                    f"taskId={newValues[i]['id']}, "
                    f"status={newValues[i]['status']}, "
                    f"task ended"
                )

                base.setGlobalValue("name", "false")


class FalconTaskRecordStatus(IntEnum):
    Created = 100
    Running = 120
    Error = 140
    Finished = 160
    Cancelled = 180
    Failed = 200


# Custom script method that returns custom content.
# return base.jsonToString({
#     "fatal": False,
#     "error": False,
#     "errorMsg": "",
#     "outputParams": {
#         "result": "Success"
#     }
# })