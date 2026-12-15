import { useContext } from "react";

import { APIContext } from "../contexts";
import { BudyAPI } from "../api/budy";

export const useAPI = (): BudyAPI => {
    return useContext(APIContext);
};
