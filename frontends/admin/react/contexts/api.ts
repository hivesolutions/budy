import { createContext } from "react";

import { BudyAPI } from "../api/budy";

export const APIContext = createContext<BudyAPI>(
    new BudyAPI()
);
