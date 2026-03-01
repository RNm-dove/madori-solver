from ortools.linear_solver import pywraplp

def main():
    # Create the solver
    solver = pywraplp.Solver.CreateSolver('GLOP')
    if not solver:
        print("Solver not available.")
        return

    # Define the variables
    x = solver.NumVar(0, solver.infinity(), 'x')
    y = solver.NumVar(0, solver.infinity(), 'y')

    print('Number of variables =', solver.NumVariables())

    # Define the constraints
    solver.Add(2 * x + y <= 14)
    solver.Add(3 * x - y >= 0)
    solver.Add(x - y <= 2)
    solver.Add(x - y >= -2)

    print('Number of constraints =', solver.NumConstraints())

    # Define the objective function
    solver.Maximize(3 * x + 4 * y)

    # Solve the problem
    status = solver.Solve()

    if status == pywraplp.Solver.OPTIMAL:
        print('Solution:')
        print('x =', x.solution_value())
        print('y =', y.solution_value())
        print('Optimal objective value =', solver.Objective().Value())
    else:
        print('The problem does not have an optimal solution.')

if __name__ == '__main__':
    main()