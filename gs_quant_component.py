"""GS Quant extracted pure arithmetic component.
Copyright 2019 Goldman Sachs; Apache-2.0. See third_party/gs_quant/LICENSE and NOTICE.
Original: gs_quant/markets/hedge.py Hedge.t_cost, pinned 3c41af62822a5aea08e9ccb6c6fa04306d3ee165.
Modification: removed staticmethod/class wrapper and added validated caller in derivatives_risk.
"""

def t_cost(basis_points, notional_traded):
    """
    Function designed to compute the transaction costs associated with trading a notional
    amount of an asset to rebalance a portfolio.

    :param basis_points: float, the number of basis points to use as an approximation when computing transaction
                                costs to trade each asset that is rebalanced and that will be converted to a
                                percentage (e.g. 20.43)
    :param notional_traded: float, notional amount of the asset that is being traded to rebalance the portfolio
    :return: float, the total transaction cost of trading a particular notional amount of an asset
    """
    return (basis_points * 1e-4) * notional_traded
