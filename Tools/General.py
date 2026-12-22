import datetime

def get_date_time()-> str:
    """
    Gets the current time and date
    :return: The current time and date
    """
    return str(datetime.datetime.now().strftime("%A %d %B %Y, %H:%M"))

