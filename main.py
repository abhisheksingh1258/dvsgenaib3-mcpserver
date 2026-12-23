import sqlite3
from datetime import datetime
from pathlib import Path
from fastmcp import FastMCP  

#create a fastmcp server instance
mcp = FastMCP(name="Expense Tracker")

#sqlite database setup
db_path = Path(__file__).parent / "expenses.db"

#Allowed Categories
ALLOWED_CATEGORIES = ["food", "travel","shopping","rent","utilities",
                      "health","education","salary","business","entertainment","other"]

def get_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(db_path)
    return conn

def init_db():
    """Initializes the database and creates transactions table if it doesn't exist.
    This function is called when the server starts to ensure the database is ready for use.
    This function is safe to call multiple times."""
    with get_connection() as conn:
        conn.execute(""" create table if not exists transactions (
            id integer primary key autoincrement,
            type TEXT not null,
            amount REAL not null,
            category TEXT not null,
            description TEXT,
            created_at TEXT not null
        )""")   
        conn.commit()

def validate_category(category: str)->str:
    """Validates the category against the allowed categories."""
    if not category:
        raise ValueError("category is required")
    category = category.lower().strip()

    if category not in ALLOWED_CATEGORIES:
        raise ValueError(f"Invalid category '{category}'."
                          f" Allowed categories are: {', '.join(ALLOWED_CATEGORIES)}")
    return category


def validate_amount(amount: float)->float:
    """validate amount before inerting/updating the database."""
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    return amount


@mcp.tool()
def add_expense(amount: float, category: str, description: str = "")->str:
    """
    Add a new expense transaction to the database.
    
    Example:
        add_expense(50.0, "Food", "Lunch at restaurant") 
        returns a dictionary with transaction details.
    """
    init_db()  # Ensure the database is initialized before adding an expense
    # Validate inputs
    amount = validate_amount(amount)
    category = validate_category(category)
    description = description.strip() if description else ""
    created_at = datetime.now().isoformat(timespec='seconds')

    # Insert into database
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO transactions (type, amount, category, description, created_at) VALUES (?, ?, ?, ?, ?)",
            ("expense", amount, category, description, created_at)
        )
        conn.commit()
    return f"Expense added succsessfully with ID {cursor.lastrowid}."

@mcp.tool()
def add_credit(amount: float, category: str="salary", description: str = "")->str:
    """
    Add a new credit/income transaction to the database.
    
    Example:
        add_credit(100.0, "Salary", "Monthly salary") 
        returns a dictionary with transaction details.
    """
    init_db()  # Ensure the database is initialized before adding a credit
    # Validate inputs
    amount = validate_amount(amount)
    category = validate_category(category)
    description = description.strip() if description else ""
    created_at = datetime.now().isoformat(timespec='seconds')

    # Insert into database
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO transactions (type, amount, category, description, created_at) VALUES (?, ?, ?, ?, ?)",
            ("credit", amount, category, description, created_at)
        )
        conn.commit()
    return f"Credit added succsessfully with ID {cursor.lastrowid}."

@mcp.tool()
def list_transactions(limit: int = 10)->list[dict]:
    """
    List transactions from the database with optional filtering by type and category.
    
    Example:
        list_transactions(transaction_type="expense", category="Food") 
        returns a list of expense transactions in the Food category.
    """
    init_db()  # Ensure the database is initialized before listing transactions
    if limit <= 0:
        limit=10  # Default limit if invalid value is provided
    if limit > 100:
        limit=100  # Maximum limit to prevent excessive data retrieval

    with get_connection() as conn:
        conn.row_factory=sqlite3.Row  # Enable dictionary-like access to rows
        rows=conn.execute(
            """SELECT id,type,amount,category,description,created_at from transactions
            order by id DESC LIMIT ?""", (limit,),
        ).fetchall()
    return [dict(row) for row in rows]

@mcp.tool()
def summarize_transactions()->dict:
    """
    Summarize  total expenses, total credits, and net balance and category wise summary.
    
    Example:
        summarize_transactions() 
        returns a dictionary with total expenses, total credits, and net balance.
    """
    init_db()  # Ensure the database is initialized before summarizing transactions
    with get_connection() as conn:
        expense_total=conn.execute(
            """SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type='expense'""").fetchone()[0]
        credit_total=conn.execute(
            """SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE type='credit'""").fetchone()[0]
        category_rows=conn.execute(
            """select category,type, COALESCE(SUM(amount), 0) as total from transactions group by category,type
            order by total DESC""").fetchall()
    balance=credit_total-expense_total

    return {
            "total_expenses": expense_total,
            "total_credits": credit_total,
            "net_balance": balance,
            "category_summary":[
                {
                    "category": row[0],
                    "type": row[1],
                    "total": row[2]
                }
                for row in category_rows
            ],
        }


@mcp.tool()
def edit_transaction(transaction_id: int, amount: float = None, category: str = None, description: str = None)->str:
    """
    Edit an existing transaction by ID in the database.
    
    Example:
        edit_transaction(1, amount=60.0, category="Food", description="Updated lunch expense") 
        returns a success message.
    """
    init_db()  # Ensure the database is initialized before editing a transaction

    if transaction_id<=0:
        raise ValueError("transaction_id must be a positive integer.")
    amount = validate_amount(amount) if amount is not None else None
    category = validate_category(category) if category is not None else None
    description = description.strip() if description is not None else None

    with get_connection() as conn:
        cursor = conn.execute("""update transactions set Amount=?,category=?
                              description=? where id=?""", (amount, category, description, transaction_id),
                              )
        conn.commit()
    if cursor.rowcount == 0:
        raise ValueError(f"No transaction found with ID {transaction_id}.")

    return f"Transaction with ID {transaction_id} updated successfully."

@mcp.tool()
def delete_transaction(transaction_id: int)->str:
    """
    Delete a transaction by ID from the database.
    
    Example:
        delete_transaction(1) 
        returns a success message.
    """
    init_db()  # Ensure the database is initialized before deleting a transaction

    if transaction_id<=0:
        raise ValueError("transaction_id must be a positive integer.")

    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM transactions WHERE id=?", (transaction_id,))
        conn.commit()
    if cursor.rowcount == 0:
        raise ValueError(f"No transaction found with ID {transaction_id}.")

    return f"Transaction with ID {transaction_id} deleted successfully."

@mcp.tool()
def list_categories()->list[str]:
    """
    List all allowed categories for transactions.
    
    Example:
        list_categories() 
        returns a list of allowed categories.
    """
    return ALLOWED_CATEGORIES

@mcp.tool()
def get_database_location()->str:
    """
    Get the location of the SQLite database file.
    
    Example:
        get_database_location() 
        returns the path to the database file.
    """
    init_db()  # Ensure the database is initialized before retrieving its location
    return str(db_path)

@mcp.resource("expense://categories")
def expense_categories()->str:
    """
    provide allowed expense categories as a resource."""
    return "\n".join(ALLOWED_CATEGORIES)

if __name__ == "__main__":
    init_db()  # Ensure the database is initialized before starting the server
    #run the server
    mcp.run(transport="http", host="0.0.0.0", port=8000)
