db_set () {
    echo "$1,$2" >> database_big
}

db_get () {
    grep "^$1," database_big | sed -e "s/^$1,//" | tail -n 1
}
